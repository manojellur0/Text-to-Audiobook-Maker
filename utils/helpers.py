"""Formatting and text measurement helper functions."""

from datetime import datetime
import re


def count_words(text: str) -> int:
    """Count words in text."""
    if not text:
        return 0
    return len(re.findall(r"\b\w+\b", text))


def count_characters(text: str) -> int:
    """Count characters in text."""
    return len(text) if text else 0


def estimate_reading_duration(text: str, words_per_minute: int = 155, speed: float = 1.0) -> float:
    """Estimate spoken audio duration in seconds."""
    words = count_words(text)
    if words == 0:
        return 0.0
    effective_wpm = max(50.0, words_per_minute * max(0.5, speed))
    return round((words / effective_wpm) * 60.0, 1)


def format_duration(seconds: float | int | None) -> str:
    """Format seconds into MM:SS or HH:MM:SS."""
    if not seconds or seconds < 0:
        return "00:00"
    total = int(round(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_file_size(num_bytes: int | None) -> str:
    """Format byte count into human-readable string."""
    if not num_bytes or num_bytes <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{num_bytes} B"


def format_timestamp(iso_str: str | None) -> str:
    """Format an ISO timestamp string into a friendly display string."""
    if not iso_str:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%b %d, %Y · %I:%M %p")
    except ValueError:
        return iso_str
