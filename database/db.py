"""SQLite database manager with parameterized queries and schema initialization."""

from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sqlite3
from typing import Any, Iterator
import uuid

import config
from database.models import Audiobook, Chapter, GenerationHistoryEntry
from utils.logger import get_logger

logger = get_logger("database")


class DatabaseManager:
    """Manages SQLite persistence for audiobooks, chapters, history, and settings."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else config.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def get_connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a SQLite connection with row_factory and foreign keys enabled."""
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception as exc:
            conn.rollback()
            logger.error("Database transaction failed: %s", exc)
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        """Create database tables and default user settings if they do not exist."""
        with self.get_connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS Audiobooks (
                    audiobook_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    source_filename TEXT DEFAULT '',
                    audio_filename TEXT NOT NULL,
                    audio_path TEXT NOT NULL,
                    voice TEXT NOT NULL,
                    language TEXT NOT NULL,
                    speed REAL DEFAULT 1.0,
                    format TEXT NOT NULL,
                    duration REAL DEFAULT 0.0,
                    file_size INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'completed',
                    engine TEXT NOT NULL DEFAULT 'edge-tts',
                    source_text TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS Chapters (
                    chapter_id TEXT PRIMARY KEY,
                    audiobook_id TEXT NOT NULL,
                    chapter_title TEXT NOT NULL,
                    chapter_number INTEGER NOT NULL,
                    audio_path TEXT NOT NULL,
                    duration REAL DEFAULT 0.0,
                    FOREIGN KEY (audiobook_id) REFERENCES Audiobooks(audiobook_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS Generation_History (
                    history_id TEXT PRIMARY KEY,
                    audiobook_id TEXT,
                    source_type TEXT NOT NULL,
                    generation_date TEXT NOT NULL,
                    generation_status TEXT NOT NULL,
                    error_message TEXT DEFAULT '',
                    title TEXT DEFAULT '',
                    voice TEXT DEFAULT '',
                    language TEXT DEFAULT '',
                    format TEXT DEFAULT '',
                    source_preview TEXT DEFAULT '',
                    audio_path TEXT DEFAULT '',
                    FOREIGN KEY (audiobook_id) REFERENCES Audiobooks(audiobook_id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS User_Settings (
                    setting_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    setting_name TEXT UNIQUE NOT NULL,
                    setting_value TEXT NOT NULL
                );
                """
            )

        defaults = {
            "theme": "light",
            "default_engine": config.DEFAULT_ENGINE,
            "default_voice": config.DEFAULT_VOICE,
            "default_language": config.DEFAULT_LANGUAGE,
            "default_speed": str(config.DEFAULT_SPEED),
            "default_format": config.DEFAULT_FORMAT,
            "default_volume": str(config.DEFAULT_VOLUME),
        }
        for name, value in defaults.items():
            if self.get_setting(name) is None:
                self.set_setting(name, value)

    # ------------------------------------------------------------------
    # Audiobooks CRUD
    # ------------------------------------------------------------------
    def create_audiobook(self, audiobook: Audiobook) -> Audiobook:
        """Insert a new audiobook and its chapters."""
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO Audiobooks (
                    audiobook_id, title, source_filename, audio_filename,
                    audio_path, voice, language, speed, format, duration,
                    file_size, created_at, status, engine, source_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    audiobook.audiobook_id,
                    audiobook.title,
                    audiobook.source_filename,
                    audiobook.audio_filename,
                    audiobook.audio_path,
                    audiobook.voice,
                    audiobook.language,
                    audiobook.speed,
                    audiobook.format,
                    audiobook.duration,
                    audiobook.file_size,
                    audiobook.created_at,
                    audiobook.status,
                    audiobook.engine,
                    audiobook.source_text,
                ),
            )
            for ch in audiobook.chapters:
                conn.execute(
                    """
                    INSERT INTO Chapters (
                        chapter_id, audiobook_id, chapter_title,
                        chapter_number, audio_path, duration
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ch.chapter_id,
                        audiobook.audiobook_id,
                        ch.chapter_title,
                        ch.chapter_number,
                        ch.audio_path,
                        ch.duration,
                    ),
                )
        return audiobook

    def get_audiobook(self, audiobook_id: str) -> Audiobook | None:
        """Retrieve a single audiobook with its chapters."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM Audiobooks WHERE audiobook_id = ?",
                (audiobook_id,),
            ).fetchone()
            if not row:
                return None
            chapters = self._get_chapters_conn(conn, audiobook_id)
            return self._row_to_audiobook(row, chapters)

    def list_audiobooks(
        self,
        search: str = "",
        fmt: str = "",
        language: str = "",
        voice: str = "",
        date_filter: str = "",
        sort_by: str = "newest",
        limit: int | None = None,
    ) -> list[Audiobook]:
        """Search, filter, and sort audiobooks."""
        query = "SELECT * FROM Audiobooks WHERE 1=1"
        params: list[Any] = []

        if search.strip():
            like = f"%{search.strip()}%"
            query += (
                " AND (title LIKE ? OR source_filename LIKE ? "
                "OR language LIKE ? OR voice LIKE ? OR created_at LIKE ?)"
            )
            params.extend([like, like, like, like, like])

        if fmt and fmt != "all":
            query += " AND LOWER(format) = LOWER(?)"
            params.append(fmt)

        if language and language != "all":
            query += " AND language = ?"
            params.append(language)

        if voice and voice != "all":
            query += " AND voice = ?"
            params.append(voice)

        if date_filter and date_filter.strip():
            query += " AND created_at LIKE ?"
            params.append(f"{date_filter.strip()}%")

        sort_map = {
            "newest": "created_at DESC",
            "oldest": "created_at ASC",
            "title_asc": "LOWER(title) ASC",
            "longest": "duration DESC",
            "shortest": "duration ASC",
        }
        order_clause = sort_map.get(sort_by, "created_at DESC")
        query += f" ORDER BY {order_clause}"

        if limit is not None and limit > 0:
            query += " LIMIT ?"
            params.append(limit)

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            result: list[Audiobook] = []
            for row in rows:
                chapters = self._get_chapters_conn(conn, row["audiobook_id"])
                result.append(self._row_to_audiobook(row, chapters))
            return result

    def rename_audiobook(self, audiobook_id: str, new_title: str) -> bool:
        """Update an audiobook's title."""
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE Audiobooks SET title = ? WHERE audiobook_id = ?",
                (new_title, audiobook_id),
            )
            return cur.rowcount > 0

    def delete_audiobook(self, audiobook_id: str) -> bool:
        """Delete an audiobook (chapters cascade automatically)."""
        with self.get_connection() as conn:
            cur = conn.execute(
                "DELETE FROM Audiobooks WHERE audiobook_id = ?",
                (audiobook_id,),
            )
            return cur.rowcount > 0

    def get_chapters(self, audiobook_id: str) -> list[Chapter]:
        """Return ordered chapters for an audiobook."""
        with self.get_connection() as conn:
            return self._get_chapters_conn(conn, audiobook_id)

    def _get_chapters_conn(self, conn: sqlite3.Connection, audiobook_id: str) -> list[Chapter]:
        rows = conn.execute(
            "SELECT * FROM Chapters WHERE audiobook_id = ? ORDER BY chapter_number ASC",
            (audiobook_id,),
        ).fetchall()
        return [
            Chapter(
                chapter_id=r["chapter_id"],
                audiobook_id=r["audiobook_id"],
                chapter_title=r["chapter_title"],
                chapter_number=r["chapter_number"],
                audio_path=r["audio_path"],
                duration=r["duration"] or 0.0,
            )
            for r in rows
        ]

    @staticmethod
    def _row_to_audiobook(row: sqlite3.Row, chapters: list[Chapter]) -> Audiobook:
        return Audiobook(
            audiobook_id=row["audiobook_id"],
            title=row["title"],
            source_filename=row["source_filename"] or "",
            audio_filename=row["audio_filename"],
            audio_path=row["audio_path"],
            voice=row["voice"],
            language=row["language"],
            speed=row["speed"] or 1.0,
            format=row["format"],
            duration=row["duration"] or 0.0,
            file_size=row["file_size"] or 0,
            created_at=row["created_at"],
            status=row["status"],
            engine=row["engine"] or "edge-tts",
            source_text=row["source_text"] or "",
            chapters=chapters,
        )

    # ------------------------------------------------------------------
    # Generation History
    # ------------------------------------------------------------------
    def add_history_entry(
        self,
        source_type: str,
        generation_status: str,
        audiobook_id: str | None = None,
        error_message: str = "",
        title: str = "",
        voice: str = "",
        language: str = "",
        fmt: str = "",
        source_preview: str = "",
        audio_path: str = "",
    ) -> GenerationHistoryEntry:
        """Record a conversion attempt in Generation_History."""
        entry = GenerationHistoryEntry(
            history_id=str(uuid.uuid4()),
            audiobook_id=audiobook_id,
            source_type=source_type,
            generation_date=datetime.now().isoformat(timespec="seconds"),
            generation_status=generation_status,
            error_message=error_message,
            title=title,
            voice=voice,
            language=language,
            format=fmt,
            source_preview=source_preview[:300],
            audio_path=audio_path,
        )
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO Generation_History (
                    history_id, audiobook_id, source_type, generation_date,
                    generation_status, error_message, title, voice,
                    language, format, source_preview, audio_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.history_id,
                    entry.audiobook_id,
                    entry.source_type,
                    entry.generation_date,
                    entry.generation_status,
                    entry.error_message,
                    entry.title,
                    entry.voice,
                    entry.language,
                    entry.format,
                    entry.source_preview,
                    entry.audio_path,
                ),
            )
        return entry

    def list_history(
        self,
        search: str = "",
        status: str = "",
    ) -> list[GenerationHistoryEntry]:
        """List generation history entries, newest first."""
        query = "SELECT * FROM Generation_History WHERE 1=1"
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            query += (
                " AND (title LIKE ? OR source_type LIKE ? "
                "OR voice LIKE ? OR language LIKE ? OR source_preview LIKE ?)"
            )
            params.extend([like, like, like, like, like])
        if status and status != "all":
            query += " AND generation_status = ?"
            params.append(status)
        query += " ORDER BY generation_date DESC"

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [
                GenerationHistoryEntry(
                    history_id=r["history_id"],
                    audiobook_id=r["audiobook_id"],
                    source_type=r["source_type"],
                    generation_date=r["generation_date"],
                    generation_status=r["generation_status"],
                    error_message=r["error_message"] or "",
                    title=r["title"] or "",
                    voice=r["voice"] or "",
                    language=r["language"] or "",
                    format=r["format"] or "",
                    source_preview=r["source_preview"] or "",
                    audio_path=r["audio_path"] or "",
                )
                for r in rows
            ]

    def delete_history_entry(self, history_id: str) -> bool:
        """Delete a single history entry."""
        with self.get_connection() as conn:
            cur = conn.execute(
                "DELETE FROM Generation_History WHERE history_id = ?",
                (history_id,),
            )
            return cur.rowcount > 0

    def clear_history(self) -> int:
        """Delete all generation history entries."""
        with self.get_connection() as conn:
            cur = conn.execute("DELETE FROM Generation_History")
            return cur.rowcount

    # ------------------------------------------------------------------
    # Dashboard & Filter Aggregates
    # ------------------------------------------------------------------
    def get_dashboard_stats(self) -> dict[str, Any]:
        """Return aggregated dashboard statistics."""
        with self.get_connection() as conn:
            ab_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_audiobooks,
                    COALESCE(SUM(duration), 0.0) AS total_duration,
                    COALESCE(SUM(file_size), 0) AS total_size
                FROM Audiobooks
                """
            ).fetchone()
            doc_row = conn.execute(
                """
                SELECT COUNT(*) AS docs_converted
                FROM Audiobooks
                WHERE source_filename IS NOT NULL AND source_filename != ''
                """
            ).fetchone()
            hist_row = conn.execute(
                "SELECT COUNT(*) AS total_generations FROM Generation_History"
            ).fetchone()

            return {
                "total_audiobooks": ab_row["total_audiobooks"] if ab_row else 0,
                "total_duration": ab_row["total_duration"] if ab_row else 0.0,
                "total_size": ab_row["total_size"] if ab_row else 0,
                "docs_converted": doc_row["docs_converted"] if doc_row else 0,
                "total_generations": hist_row["total_generations"] if hist_row else 0,
            }

    def get_distinct_filter_values(self) -> dict[str, list[str]]:
        """Return distinct languages and voices present in the library."""
        with self.get_connection() as conn:
            langs = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT language FROM Audiobooks WHERE language != '' ORDER BY language"
                ).fetchall()
            ]
            voices = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT voice FROM Audiobooks WHERE voice != '' ORDER BY voice"
                ).fetchall()
            ]
            return {"languages": langs, "voices": voices}

    # ------------------------------------------------------------------
    # User Settings
    # ------------------------------------------------------------------
    def get_setting(self, name: str, default: str | None = None) -> str | None:
        """Retrieve a user setting value."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT setting_value FROM User_Settings WHERE setting_name = ?",
                (name,),
            ).fetchone()
            return row["setting_value"] if row else default

    def set_setting(self, name: str, value: str) -> None:
        """Insert or update a user setting."""
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO User_Settings (setting_name, setting_value)
                VALUES (?, ?)
                ON CONFLICT(setting_name) DO UPDATE SET setting_value = excluded.setting_value
                """,
                (name, str(value)),
            )

    def get_all_settings(self) -> dict[str, str]:
        """Return all user settings as a dictionary."""
        with self.get_connection() as conn:
            rows = conn.execute("SELECT setting_name, setting_value FROM User_Settings").fetchall()
            return {r["setting_name"]: r["setting_value"] for r in rows}
