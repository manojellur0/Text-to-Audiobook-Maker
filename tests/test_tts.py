"""Tests for TTS engines, chunking, chapter generation, retries, and AudiobookManager."""

from pathlib import Path
import wave
import pytest

import config
from database.db import DatabaseManager
from services.audio_processor import AudioProcessor
from services.audiobook_manager import AudiobookManager, GenerationRequest
from services.chapter_detector import ChapterDetector
from services.text_processor import TextProcessor
from services.tts_engine import TTSEngine, TTSEngineRegistry, TTSError, VoiceInfo


class FakeTTSEngine(TTSEngine):
    """Deterministic in-memory TTS engine for fast, offline unit testing."""

    engine_id = "fake-tts"
    display_name = "Fake Test TTS"
    native_format = "wav"
    supports_pitch = True
    supports_volume = True

    def __init__(self, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.calls: list[dict] = []

    async def list_voices(self, force_refresh: bool = False) -> list[VoiceInfo]:
        return [
            VoiceInfo(id="v-female", name="Aria", language="en-US", gender="Female", engine=self.engine_id),
            VoiceInfo(id="v-male", name="Guy", language="en-GB", gender="Male", engine=self.engine_id),
        ]

    async def synthesize(self, text: str, output_path: Path, voice: str, speed: float = 1.0, pitch: int = 0, volume: int = 100) -> Path:
        self.calls.append({"text": text, "voice": voice, "speed": speed})
        if self.fail_times > 0:
            self.fail_times -= 1
            raise TTSError("Simulated transient network error")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(output_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b"\x00\x00" * 3200)
        return output_path


@pytest.mark.asyncio
async def test_short_text_and_voice_speed_selection(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "AUDIOBOOKS_DIR", tmp_path / "audiobooks")
    monkeypatch.setattr(config, "CHAPTERS_DIR", tmp_path / "chapters")
    monkeypatch.setattr(config, "TEMP_DIR", tmp_path / "temp")
    monkeypatch.setattr(config, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(AudioProcessor, "is_ffmpeg_available", staticmethod(lambda: False))

    db = DatabaseManager(tmp_path / "test.db")
    reg = TTSEngineRegistry()
    fake = FakeTTSEngine()
    reg.register(fake)
    mgr = AudiobookManager(db=db, registry=reg)

    voices = await fake.list_voices()
    assert len(voices) == 2

    ab = await mgr.generate_audiobook(
        GenerationRequest(
            title="Short Test",
            text="Hello world, this is a short audiobook test.",
            engine_id="fake-tts",
            voice="v-male",
            language="en-GB",
            speed=1.5,
            output_format="wav",
        )
    )
    assert Path(ab.audio_path).exists()
    assert ab.voice == "v-male"
    assert ab.speed == 1.5
    assert fake.calls[0]["speed"] == 1.5
    assert db.get_audiobook(ab.audiobook_id) is not None

    # Test deletion cleans up files and DB
    assert mgr.delete_audiobook_with_files(ab.audiobook_id)
    assert not Path(ab.audio_path).exists()


@pytest.mark.asyncio
async def test_long_text_chunking_and_chapter_generation(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "AUDIOBOOKS_DIR", tmp_path / "audiobooks")
    monkeypatch.setattr(config, "CHAPTERS_DIR", tmp_path / "chapters")
    monkeypatch.setattr(config, "TEMP_DIR", tmp_path / "temp")
    monkeypatch.setattr(config, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(AudioProcessor, "is_ffmpeg_available", staticmethod(lambda: False))

    tp = TextProcessor()
    long_para = " ".join(["Sentence number one."] * 200)
    chunks = tp.chunk_text(long_para, max_chars=500)
    assert len(chunks) > 3
    assert all(len(c) <= 500 for c in chunks)

    text_with_chapters = (
        "Chapter 1: Dawn\nFirst chapter content.\n\n"
        "Chapter 2: Noon\nSecond chapter content."
    )
    chapters = ChapterDetector().detect_chapters(text_with_chapters)
    assert len(chapters) == 2
    assert chapters[0].title == "Chapter 1: Dawn"

    db = DatabaseManager(tmp_path / "test.db")
    reg = TTSEngineRegistry()
    reg.register(FakeTTSEngine())
    mgr = AudiobookManager(db=db, registry=reg)

    ab = await mgr.generate_audiobook(
        GenerationRequest(
            title="Multi Chapter Book",
            text=text_with_chapters,
            engine_id="fake-tts",
            voice="v-female",
            output_format="wav",
            split_chapters=True,
        )
    )
    assert len(ab.chapters) == 2
    assert all(Path(c.audio_path).exists() for c in ab.chapters)


@pytest.mark.asyncio
async def test_network_retry_and_tts_failure_handling(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "AUDIOBOOKS_DIR", tmp_path / "audiobooks")
    monkeypatch.setattr(config, "CHAPTERS_DIR", tmp_path / "chapters")
    monkeypatch.setattr(config, "TEMP_DIR", tmp_path / "temp")
    monkeypatch.setattr(config, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(config, "RETRY_DELAY_SECONDS", 0.01)
    monkeypatch.setattr(AudioProcessor, "is_ffmpeg_available", staticmethod(lambda: False))

    db = DatabaseManager(tmp_path / "test.db")
    reg = TTSEngineRegistry()
    # Fails once, succeeds on retry 2
    reg.register(FakeTTSEngine(fail_times=1))
    mgr = AudiobookManager(db=db, registry=reg)

    ab = await mgr.generate_audiobook(
        GenerationRequest(
            title="Retry Success",
            text="Testing retry recovery.",
            engine_id="fake-tts",
            voice="v-female",
            output_format="wav",
        )
    )
    assert Path(ab.audio_path).exists()

    # Fails more than MAX_RETRY_ATTEMPTS -> records failed history
    reg.register(FakeTTSEngine(fail_times=10))
    with pytest.raises(TTSError):
        await mgr.generate_audiobook(
            GenerationRequest(
                title="Always Fails",
                text="Should fail gracefully.",
                engine_id="fake-tts",
                voice="v-female",
                output_format="wav",
            )
        )
    history = db.list_history(status="failed")
    assert len(history) == 1
