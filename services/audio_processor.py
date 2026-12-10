"""Audio concatenation, format conversion, and duration calculation service."""

from pathlib import Path
import shutil
import wave

from utils.logger import get_logger

logger = get_logger("audio_processor")


class AudioProcessingError(Exception):
    """Raised when audio processing or conversion fails."""


class AudioProcessor:
    """Combines TTS audio chunks, adds pauses, and converts formats."""

    @staticmethod
    def is_ffmpeg_available() -> bool:
        """Check if FFmpeg is installed and available on PATH."""
        return shutil.which("ffmpeg") is not None

    def get_duration(self, file_path: Path) -> float:
        """Return audio duration in seconds."""
        if not file_path.exists():
            return 0.0

        ext = file_path.suffix.lower()
        if ext == ".wav":
            try:
                with wave.open(str(file_path), "rb") as wf:
                    frames = wf.getnframes()
                    rate = wf.getframerate()
                    return round(frames / float(rate), 2) if rate else 0.0
            except Exception as exc:
                logger.warning("Failed to read WAV duration for %s: %s", file_path, exc)

        if self.is_ffmpeg_available():
            try:
                from pydub import AudioSegment

                seg = AudioSegment.from_file(str(file_path))
                return round(len(seg) / 1000.0, 2)
            except Exception as exc:
                logger.warning("pydub duration check failed for %s: %s", file_path, exc)

        # Fallback estimate for Edge TTS 24kHz 48kbps MP3 (~6000 bytes/sec)
        if ext == ".mp3":
            try:
                size = file_path.stat().st_size
                return round(size / 6000.0, 2)
            except OSError:
                return 0.0
        return 0.0

    def combine_audio_files(
        self,
        input_paths: list[Path],
        output_path: Path,
        target_format: str = "mp3",
        pause_ms: int = 350,
    ) -> tuple[Path, float]:
        """Combine multiple audio files into output_path and return (output_path, duration_sec)."""
        valid_paths = [p for p in input_paths if p.exists() and p.stat().st_size > 0]
        if not valid_paths:
            raise AudioProcessingError("No valid audio chunks were generated to combine.")

        target_fmt = target_format.lower().lstrip(".")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg_ok = self.is_ffmpeg_available()

        if ffmpeg_ok:
            return self._combine_with_pydub(valid_paths, output_path, target_fmt, pause_ms)

        # Pure-Python fallbacks when FFmpeg is not installed
        input_exts = {p.suffix.lower().lstrip(".") for p in valid_paths}
        if input_exts == {"wav"} and target_fmt == "wav":
            return self._combine_wav_native(valid_paths, output_path, pause_ms)
        if input_exts == {"mp3"} and target_fmt == "mp3":
            return self._combine_mp3_native(valid_paths, output_path)

        raise AudioProcessingError(
            "FFmpeg is not installed on this system, so cross-format conversion "
            f"({', '.join(sorted(input_exts))} -> {target_fmt}) is unavailable. "
            "Please install FFmpeg or choose MP3 for Edge TTS / WAV for Offline pyttsx3."
        )

    def _combine_with_pydub(
        self,
        paths: list[Path],
        output_path: Path,
        target_fmt: str,
        pause_ms: int,
    ) -> tuple[Path, float]:
        try:
            from pydub import AudioSegment

            combined = AudioSegment.empty()
            silence = AudioSegment.silent(duration=max(0, pause_ms))
            for idx, p in enumerate(paths):
                seg = AudioSegment.from_file(str(p))
                if idx > 0 and pause_ms > 0:
                    combined += silence
                combined += seg

            combined.export(str(output_path), format=target_fmt)
            duration = round(len(combined) / 1000.0, 2)
            return output_path, duration
        except Exception as exc:
            logger.error("pydub audio combination failed: %s", exc)
            raise AudioProcessingError(f"Failed to combine audio files: {exc}") from exc

    def _combine_wav_native(
        self,
        paths: list[Path],
        output_path: Path,
        pause_ms: int,
    ) -> tuple[Path, float]:
        try:
            with wave.open(str(paths[0]), "rb") as first:
                params = first.getparams()
                nchannels, sampwidth, framerate = params.nchannels, params.sampwidth, params.framerate

            silence_frames = b"\x00" * int((framerate * max(0, pause_ms) / 1000.0)) * nchannels * sampwidth
            total_frames = 0

            with wave.open(str(output_path), "wb") as out_wf:
                out_wf.setparams(params)
                for idx, p in enumerate(paths):
                    if idx > 0 and silence_frames:
                        out_wf.writeframes(silence_frames)
                        total_frames += len(silence_frames) // (nchannels * sampwidth)
                    with wave.open(str(p), "rb") as in_wf:
                        frames = in_wf.readframes(in_wf.getnframes())
                        out_wf.writeframes(frames)
                        total_frames += in_wf.getnframes()

            duration = round(total_frames / float(framerate), 2) if framerate else 0.0
            return output_path, duration
        except Exception as exc:
            logger.error("Native WAV combination failed: %s", exc)
            raise AudioProcessingError(f"Failed to combine WAV files: {exc}") from exc

    def _combine_mp3_native(self, paths: list[Path], output_path: Path) -> tuple[Path, float]:
        try:
            with open(output_path, "wb") as out_f:
                for p in paths:
                    data = p.read_bytes()
                    # Strip ID3v2 tag header if present so concatenated MP3 stays clean
                    if data.startswith(b"ID3") and len(data) >= 10:
                        size = (
                            ((data[6] & 0x7F) << 21)
                            | ((data[7] & 0x7F) << 14)
                            | ((data[8] & 0x7F) << 7)
                            | (data[9] & 0x7F)
                        )
                        offset = 10 + size
                        if offset < len(data):
                            data = data[offset:]
                    out_f.write(data)
            duration = self.get_duration(output_path)
            return output_path, duration
        except Exception as exc:
            logger.error("Native MP3 combination failed: %s", exc)
            raise AudioProcessingError(f"Failed to combine MP3 files: {exc}") from exc
