"""Tests for audio combination, duration measurement, and missing-FFmpeg handling."""

from pathlib import Path
import wave
import pytest

from services.audio_processor import AudioProcessingError, AudioProcessor


def _write_dummy_wav(path: Path, duration_sec: float = 0.2, rate: int = 16000) -> None:
    nframes = int(duration_sec * rate)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(b"\x00\x00" * nframes)


def test_combine_wav_native(tmp_path, monkeypatch):
    monkeypatch.setattr(AudioProcessor, "is_ffmpeg_available", staticmethod(lambda: False))
    p1 = tmp_path / "c1.wav"
    p2 = tmp_path / "c2.wav"
    _write_dummy_wav(p1, 0.25)
    _write_dummy_wav(p2, 0.25)

    proc = AudioProcessor()
    out, dur = proc.combine_audio_files([p1, p2], tmp_path / "out.wav", target_format="wav", pause_ms=100)
    assert out.exists()
    assert 0.55 <= dur <= 0.65


def test_combine_mp3_native(tmp_path, monkeypatch):
    monkeypatch.setattr(AudioProcessor, "is_ffmpeg_available", staticmethod(lambda: False))
    p1 = tmp_path / "c1.mp3"
    p2 = tmp_path / "c2.mp3"
    p1.write_bytes(b"ID3\x03\x00\x00\x00\x00\x00\x02\x00\x00" + b"\xff\xfb\x90\x00" * 100)
    p2.write_bytes(b"\xff\xfb\x90\x00" * 100)

    proc = AudioProcessor()
    out, dur = proc.combine_audio_files([p1, p2], tmp_path / "out.mp3", target_format="mp3")
    assert out.exists()
    assert dur > 0


def test_missing_ffmpeg_cross_format_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(AudioProcessor, "is_ffmpeg_available", staticmethod(lambda: False))
    p1 = tmp_path / "c1.mp3"
    p1.write_bytes(b"\xff\xfb\x90\x00" * 50)

    proc = AudioProcessor()
    with pytest.raises(AudioProcessingError):
        proc.combine_audio_files([p1], tmp_path / "out.wav", target_format="wav")
