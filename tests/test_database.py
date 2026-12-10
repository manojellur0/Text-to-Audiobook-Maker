"""Tests for SQLite database CRUD, search, history, and settings."""

from database.db import DatabaseManager
from database.models import Audiobook, Chapter


def _make_audiobook(ab_id: str = "ab-1", title: str = "Test Book", fmt: str = "mp3", duration: float = 42.0) -> Audiobook:
    return Audiobook(
        audiobook_id=ab_id,
        title=title,
        source_filename="source.txt",
        audio_filename=f"{ab_id}.{fmt}",
        audio_path=f"/tmp/{ab_id}.{fmt}",
        voice="en-US-AriaNeural",
        language="en-US",
        speed=1.0,
        format=fmt,
        duration=duration,
        file_size=2048,
        created_at="2026-12-08T10:00:00",
        status="completed",
        engine="edge-tts",
        source_text="Hello world",
        chapters=[
            Chapter(
                chapter_id=f"{ab_id}-ch1",
                audiobook_id=ab_id,
                chapter_title="Chapter 1",
                chapter_number=1,
                audio_path=f"/tmp/{ab_id}_ch1.{fmt}",
                duration=duration,
            )
        ],
    )


def test_audiobook_crud_and_search(tmp_path):
    db = DatabaseManager(tmp_path / "test.db")
    ab1 = _make_audiobook("ab-1", "Alpha Story", "mp3", 30.0)
    ab2 = _make_audiobook("ab-2", "Beta Guide", "wav", 90.0)
    db.create_audiobook(ab1)
    db.create_audiobook(ab2)

    fetched = db.get_audiobook("ab-1")
    assert fetched is not None
    assert fetched.title == "Alpha Story"
    assert len(fetched.chapters) == 1

    assert len(db.list_audiobooks(search="Beta")) == 1
    assert len(db.list_audiobooks(fmt="wav")) == 1
    longest = db.list_audiobooks(sort_by="longest")
    assert longest[0].audiobook_id == "ab-2"

    assert db.rename_audiobook("ab-1", "Alpha Renamed")
    assert db.get_audiobook("ab-1").title == "Alpha Renamed"

    assert db.delete_audiobook("ab-1")
    assert db.get_audiobook("ab-1") is None


def test_history_and_settings(tmp_path):
    db = DatabaseManager(tmp_path / "test.db")
    entry = db.add_history_entry(
        source_type="txt",
        generation_status="completed",
        title="My History Book",
        voice="en-US-GuyNeural",
        language="en-US",
        fmt="mp3",
        source_preview="Once upon a time",
    )
    results = db.list_history(search="History")
    assert len(results) == 1
    assert results[0].history_id == entry.history_id

    assert db.delete_history_entry(entry.history_id)
    assert db.list_history() == []

    db.set_setting("theme", "dark")
    assert db.get_setting("theme") == "dark"
