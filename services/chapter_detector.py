"""Automatic and manual chapter detection for audiobook structuring."""

from dataclasses import dataclass
import re


@dataclass
class ChapterSection:
    """Represents a detected or manually defined chapter before TTS generation."""

    chapter_number: int
    title: str
    text: str


class ChapterDetector:
    """Detects chapter headings in text or splits by manual chapter markers."""

    HEADING_PATTERNS = [
        # e.g., "Chapter 1", "CHAPTER I: The Beginning", "Chapter One - Intro"
        re.compile(
            r"^(?:chapter|ch\.?)\s+(?:\d+|[ivxlcdm]+|one|two|three|four|five|six|seven|eight|nine|ten)\b.*$",
            re.IGNORECASE,
        ),
        # e.g., "Part 1", "PART II"
        re.compile(r"^(?:part|section|book)\s+(?:\d+|[ivxlcdm]+)\b.*$", re.IGNORECASE),
        # e.g., "Prologue", "Epilogue", "Introduction", "Conclusion"
        re.compile(r"^(?:prologue|epilogue|introduction|preface|foreword|conclusion|afterword)\b.*$", re.IGNORECASE),
        # Markdown headings "# Chapter Title" or "## Chapter Title"
        re.compile(r"^#{1,2}\s+.+$"),
        # Manual marker: "=== Chapter Title ==="
        re.compile(r"^={3,}\s*(.+?)\s*={3,}$"),
    ]

    def detect_chapters(self, text: str, default_title: str = "Chapter 1") -> list[ChapterSection]:
        """Split text into chapters based on heading lines.

        If no chapter headings are found, returns the entire text as a single chapter.
        """
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        sections: list[tuple[str, list[str]]] = []
        current_title: str | None = None
        current_lines: list[str] = []

        for line in lines:
            stripped = line.strip()
            heading = self._match_heading(stripped)
            if heading is not None:
                if current_lines and any(l.strip() for l in current_lines):
                    sections.append((current_title or "Introduction", current_lines))
                elif current_title is not None and not current_lines:
                    # Previous heading had no body yet; keep it if needed or replace
                    pass
                current_title = heading
                current_lines = []
            else:
                current_lines.append(line)

        if current_lines and any(l.strip() for l in current_lines):
            sections.append((current_title or default_title, current_lines))

        if not sections:
            cleaned = text.strip()
            return [ChapterSection(chapter_number=1, title=default_title, text=cleaned)] if cleaned else []

        result: list[ChapterSection] = []
        for idx, (title, body_lines) in enumerate(sections, start=1):
            body = "\n".join(body_lines).strip()
            if body:
                result.append(ChapterSection(chapter_number=idx, title=title, text=body))

        if not result and text.strip():
            return [ChapterSection(chapter_number=1, title=default_title, text=text.strip())]
        return result

    def _match_heading(self, line: str) -> str | None:
        if not line or len(line) > 100:
            return None
        for pattern in self.HEADING_PATTERNS:
            match = pattern.match(line)
            if match:
                if line.startswith("#"):
                    return line.lstrip("#").strip()
                if match.groups():
                    return match.group(1).strip()
                return line
        return None
