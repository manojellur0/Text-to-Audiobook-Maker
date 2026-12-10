"""Orchestrates audiobook generation, chunking, retries, chapters, and persistence."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable
import uuid

import config
from database.db import DatabaseManager
from database.models import Audiobook, Chapter
from services.audio_processor import AudioProcessingError, AudioProcessor
from services.chapter_detector import ChapterDetector, ChapterSection
from services.text_processor import TextProcessor
from services.tts_engine import TTSEngineRegistry, TTSError
from utils.file_manager import generate_unique_filename, safe_delete_file
from utils.logger import get_logger
from utils.validators import (
    ValidationError,
    validate_audio_format,
    validate_speed,
    validate_text_input,
    validate_title,
)

logger = get_logger("audiobook_manager")

ProgressCallback = Callable[[float, str], None]


@dataclass
class GenerationRequest:
    """Parameters for generating an audiobook."""

    title: str
    text: str
    source_filename: str = ""
    source_type: str = "text"
    engine_id: str = config.DEFAULT_ENGINE
    voice: str = config.DEFAULT_VOICE
    language: str = config.DEFAULT_LANGUAGE
    speed: float = config.DEFAULT_SPEED
    pitch: int = config.DEFAULT_PITCH
    volume: int = config.DEFAULT_VOLUME
    output_format: str = config.DEFAULT_FORMAT
    split_chapters: bool = True
    paragraph_pause_ms: int = config.DEFAULT_PARAGRAPH_PAUSE_MS
    chapter_pause_ms: int = config.DEFAULT_CHAPTER_PAUSE_MS
    manual_chapters: list[ChapterSection] | None = None


class GenerationCancelledError(Exception):
    """Raised when the user cancels an active generation job."""


class GenerationController:
    """Thread/async-safe pause, resume, and cancel controller for active generation."""

    def __init__(self) -> None:
        self._resume_event = asyncio.Event()
        self._resume_event.set()
        self.cancelled = False
        self.paused = False

    def pause(self) -> None:
        self.paused = True
        self._resume_event.clear()

    def resume(self) -> None:
        self.paused = False
        self._resume_event.set()

    def cancel(self) -> None:
        self.cancelled = True
        self.paused = False
        self._resume_event.set()

    async def checkpoint(self) -> None:
        """Wait if paused; raise GenerationCancelledError if cancelled."""
        await self._resume_event.wait()
        if self.cancelled:
            raise GenerationCancelledError("Audiobook generation was stopped by the user.")


class AudiobookManager:
    """Coordinates TTS synthesis, chunking, chapter assembly, and database storage."""

    def __init__(
        self,
        db: DatabaseManager,
        registry: TTSEngineRegistry | None = None,
        audio_processor: AudioProcessor | None = None,
        text_processor: TextProcessor | None = None,
        chapter_detector: ChapterDetector | None = None,
    ) -> None:
        self.db = db
        self.registry = registry or TTSEngineRegistry()
        self.audio_processor = audio_processor or AudioProcessor()
        self.text_processor = text_processor or TextProcessor()
        self.chapter_detector = chapter_detector or ChapterDetector()

    async def generate_preview(
        self,
        sample_text: str,
        engine_id: str,
        voice: str,
        speed: float = 1.0,
        pitch: int = 0,
        volume: int = 100,
    ) -> Path:
        """Generate a short temporary audio sample for voice preview."""
        engine = self.registry.get(engine_id)
        snippet = sample_text.strip()[:300] or "Hello! This is a preview of the selected audiobook voice."
        out_path = generate_unique_filename("preview", engine.native_format, config.TEMP_DIR)
        await engine.synthesize(
            text=snippet,
            output_path=out_path,
            voice=voice,
            speed=validate_speed(speed),
            pitch=pitch,
            volume=volume,
        )
        return out_path

    async def generate_audiobook(
        self,
        req: GenerationRequest,
        controller: GenerationController | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> Audiobook:
        """Run the full audiobook generation pipeline and persist to SQLite."""
        ctrl = controller or GenerationController()
        temp_files: list[Path] = []
        created_chapter_files: list[Path] = []

        cleaned_text = validate_text_input(req.text)
        title = validate_title(req.title)
        fmt = validate_audio_format(req.output_format)
        speed = validate_speed(req.speed)
        engine = self.registry.get(req.engine_id)

        # Pre-check FFmpeg if cross-format conversion is requested
        if engine.native_format != fmt and not self.audio_processor.is_ffmpeg_available():
            raise AudioProcessingError(
                f"FFmpeg is required to export {fmt.upper()} from {engine.display_name} "
                f"(which natively outputs {engine.native_format.upper()}). "
                f"Please select {engine.native_format.upper()} or install FFmpeg."
            )

        audiobook_id = str(uuid.uuid4())
        job_temp_dir = config.TEMP_DIR / audiobook_id
        job_temp_dir.mkdir(parents=True, exist_ok=True)

        def report(pct: float, msg: str) -> None:
            if on_progress:
                on_progress(max(0.0, min(1.0, pct)), msg)

        try:
            report(0.03, "Analyzing text and chapters...")
            if req.manual_chapters:
                chapters_in = req.manual_chapters
            elif req.split_chapters:
                chapters_in = self.chapter_detector.detect_chapters(cleaned_text, default_title=title)
            else:
                chapters_in = [ChapterSection(chapter_number=1, title=title, text=cleaned_text)]

            # Prepare chunk plan for accurate progress tracking
            chapter_plans: list[tuple[ChapterSection, list[str]]] = []
            total_chunks = 0
            for ch in chapters_in:
                chunks = self.text_processor.chunk_text(ch.text)
                if chunks:
                    chapter_plans.append((ch, chunks))
                    total_chunks += len(chunks)

            if total_chunks == 0:
                raise ValidationError("No speakable text chunks were found.")

            completed_chunks = 0
            chapter_models: list[Chapter] = []
            chapter_audio_paths: list[Path] = []

            for ch_section, chunks in chapter_plans:
                chunk_paths: list[Path] = []
                for idx, chunk_text in enumerate(chunks, start=1):
                    await ctrl.checkpoint()
                    report(
                        0.05 + 0.80 * (completed_chunks / total_chunks),
                        f"Synthesizing '{ch_section.title}' (chunk {idx}/{len(chunks)})...",
                    )
                    chunk_path = job_temp_dir / f"ch{ch_section.chapter_number:03d}_part{idx:04d}.{engine.native_format}"
                    await self._synthesize_with_retry(
                        engine=engine,
                        text=chunk_text,
                        output_path=chunk_path,
                        voice=req.voice,
                        speed=speed,
                        pitch=req.pitch,
                        volume=req.volume,
                        controller=ctrl,
                    )
                    chunk_paths.append(chunk_path)
                    temp_files.append(chunk_path)
                    completed_chunks += 1

                await ctrl.checkpoint()
                report(
                    0.05 + 0.80 * (completed_chunks / total_chunks),
                    f"Assembling chapter '{ch_section.title}'...",
                )
                ch_dir = config.CHAPTERS_DIR / audiobook_id
                ch_out_path = generate_unique_filename(
                    f"ch{ch_section.chapter_number:02d}_{ch_section.title}",
                    fmt,
                    ch_dir,
                )
                _, ch_duration = self.audio_processor.combine_audio_files(
                    input_paths=chunk_paths,
                    output_path=ch_out_path,
                    target_format=fmt,
                    pause_ms=req.paragraph_pause_ms,
                )
                created_chapter_files.append(ch_out_path)
                chapter_audio_paths.append(ch_out_path)
                chapter_models.append(
                    Chapter(
                        chapter_id=str(uuid.uuid4()),
                        audiobook_id=audiobook_id,
                        chapter_title=ch_section.title,
                        chapter_number=ch_section.chapter_number,
                        audio_path=str(ch_out_path),
                        duration=ch_duration,
                    )
                )

            await ctrl.checkpoint()
            report(0.90, "Combining chapters into final audiobook...")
            final_path = generate_unique_filename(title, fmt, config.AUDIOBOOKS_DIR)
            _, total_duration = self.audio_processor.combine_audio_files(
                input_paths=chapter_audio_paths,
                output_path=final_path,
                target_format=fmt,
                pause_ms=req.chapter_pause_ms,
            )

            file_size = final_path.stat().st_size if final_path.exists() else 0
            audiobook = Audiobook(
                audiobook_id=audiobook_id,
                title=title,
                source_filename=req.source_filename,
                audio_filename=final_path.name,
                audio_path=str(final_path),
                voice=req.voice,
                language=req.language,
                speed=speed,
                format=fmt,
                duration=total_duration,
                file_size=file_size,
                created_at=datetime.now().isoformat(timespec="seconds"),
                status="completed",
                engine=req.engine_id,
                source_text=cleaned_text,
                chapters=chapter_models,
            )

            report(0.97, "Saving audiobook to library...")
            self.db.create_audiobook(audiobook)
            self.db.add_history_entry(
                source_type=req.source_type,
                generation_status="completed",
                audiobook_id=audiobook.audiobook_id,
                title=audiobook.title,
                voice=audiobook.voice,
                language=audiobook.language,
                fmt=audiobook.format,
                source_preview=cleaned_text[:250],
                audio_path=audiobook.audio_path,
            )
            report(1.0, "Audiobook ready!")
            return audiobook

        except GenerationCancelledError as exc:
            for f in created_chapter_files:
                safe_delete_file(f)
            self.db.add_history_entry(
                source_type=req.source_type,
                generation_status="cancelled",
                error_message=str(exc),
                title=title,
                voice=req.voice,
                language=req.language,
                fmt=fmt,
                source_preview=cleaned_text[:250],
            )
            raise
        except Exception as exc:
            for f in created_chapter_files:
                safe_delete_file(f)
            self.db.add_history_entry(
                source_type=req.source_type,
                generation_status="failed",
                error_message=str(exc),
                title=title,
                voice=req.voice,
                language=req.language,
                fmt=fmt,
                source_preview=cleaned_text[:250],
            )
            raise
        finally:
            for tmp in temp_files:
                safe_delete_file(tmp)
            try:
                if job_temp_dir.exists():
                    job_temp_dir.rmdir()
            except OSError:
                pass

    async def _synthesize_with_retry(
        self,
        engine,
        text: str,
        output_path: Path,
        voice: str,
        speed: float,
        pitch: int,
        volume: int,
        controller: GenerationController,
    ) -> Path:
        """Synthesize a single chunk with automatic retries on transient errors."""
        last_exc: Exception | None = None
        for attempt in range(1, config.MAX_RETRY_ATTEMPTS + 1):
            await controller.checkpoint()
            try:
                return await engine.synthesize(
                    text=text,
                    output_path=output_path,
                    voice=voice,
                    speed=speed,
                    pitch=pitch,
                    volume=volume,
                )
            except TTSError as exc:
                last_exc = exc
                logger.warning(
                    "Chunk synthesis attempt %d/%d failed: %s",
                    attempt,
                    config.MAX_RETRY_ATTEMPTS,
                    exc,
                )
                if attempt < config.MAX_RETRY_ATTEMPTS:
                    await asyncio.sleep(config.RETRY_DELAY_SECONDS * attempt)
        raise TTSError(f"Failed after {config.MAX_RETRY_ATTEMPTS} attempts: {last_exc}")

    def delete_audiobook_with_files(self, audiobook_id: str) -> bool:
        """Delete an audiobook record and its associated audio/chapter files."""
        audiobook = self.db.get_audiobook(audiobook_id)
        if not audiobook:
            return False

        safe_delete_file(audiobook.audio_path)
        for ch in audiobook.chapters:
            safe_delete_file(ch.audio_path)

        ch_dir = config.CHAPTERS_DIR / audiobook_id
        if ch_dir.exists() and ch_dir.is_dir():
            try:
                ch_dir.rmdir()
            except OSError:
                pass

        return self.db.delete_audiobook(audiobook_id)
