"""Input, file, and parameter validators with user-friendly error messages."""

from pathlib import Path
import re

import config


class ValidationError(ValueError):
    """Raised when user input or uploaded files fail validation."""


def validate_text_input(text: str | None) -> str:
    """Validate and normalize text input for TTS conversion."""
    if text is None or not text.strip():
        raise ValidationError("Please enter or upload some text before generating an audiobook.")
    cleaned = text.strip()
    if len(cleaned) < config.MIN_TEXT_LENGTH:
        raise ValidationError("Text is too short to convert to speech.")
    if len(cleaned) > config.MAX_TEXT_LENGTH:
        raise ValidationError(
            f"Text exceeds the maximum supported length of {config.MAX_TEXT_LENGTH:,} characters."
        )
    return cleaned


def validate_uploaded_file(filename: str, file_size: int) -> str:
    """Validate an uploaded document's extension and file size. Returns lowercase extension."""
    if not filename:
        raise ValidationError("No file was selected for upload.")

    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        supported = ", ".join(sorted(config.ALLOWED_EXTENSIONS))
        raise ValidationError(f"Unsupported file format '{ext or 'unknown'}'. Supported formats: {supported}.")

    if file_size <= 0:
        raise ValidationError("The uploaded file is empty.")

    if file_size > config.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(
            f"File size exceeds the {config.MAX_UPLOAD_SIZE_MB} MB limit."
        )
    return ext


def sanitize_filename(filename: str, default_stem: str = "audiobook") -> str:
    """Sanitize a filename or title to prevent path traversal and invalid OS characters."""
    base = Path(filename).name
    stem = Path(base).stem if Path(base).suffix else base
    # Replace unsafe characters with underscores
    safe = re.sub(r"[^A-Za-z0-9\-_ ]+", "_", stem).strip(" ._")
    safe = re.sub(r"\s+", "_", safe)
    return (safe[:80] or default_stem)


def validate_audio_format(fmt: str) -> str:
    """Validate output audio format."""
    normalized = (fmt or "").strip().lower().lstrip(".")
    if normalized not in config.SUPPORTED_FORMATS:
        raise ValidationError(
            f"Unsupported audio format '{fmt}'. Supported formats: {', '.join(config.SUPPORTED_FORMATS)}."
        )
    return normalized


def validate_speed(speed: float) -> float:
    """Validate speaking speed multiplier."""
    try:
        val = float(speed)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Speaking speed must be a valid number.") from exc
    if not (0.5 <= val <= 2.5):
        raise ValidationError("Speaking speed must be between 0.5x and 2.5x.")
    return round(val, 2)


def validate_title(title: str | None, fallback: str = "Untitled Audiobook") -> str:
    """Validate and clean an audiobook title."""
    cleaned = re.sub(r"\s+", " ", (title or "")).strip()
    if not cleaned:
        return fallback
    return cleaned[:120]
