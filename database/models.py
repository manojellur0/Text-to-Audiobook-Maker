"""Data models for audiobooks, chapters, generation history, and user settings."""

from dataclasses import dataclass, field


@dataclass
class Chapter:
    """Represents a single chapter belonging to an audiobook."""

    chapter_id: str
    audiobook_id: str
    chapter_title: str
    chapter_number: int
    audio_path: str
    duration: float = 0.0


@dataclass
class Audiobook:
    """Represents a generated audiobook record."""

    audiobook_id: str
    title: str
    source_filename: str
    audio_filename: str
    audio_path: str
    voice: str
    language: str
    speed: float
    format: str
    duration: float
    file_size: int
    created_at: str
    status: str = "completed"
    engine: str = "edge-tts"
    source_text: str = ""
    chapters: list[Chapter] = field(default_factory=list)


@dataclass
class GenerationHistoryEntry:
    """Represents a generation history log entry."""

    history_id: str
    audiobook_id: str | None
    source_type: str
    generation_date: str
    generation_status: str
    error_message: str = ""
    title: str = ""
    voice: str = ""
    language: str = ""
    format: str = ""
    source_preview: str = ""
    audio_path: str = ""
