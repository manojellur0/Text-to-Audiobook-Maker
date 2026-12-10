"""Text normalization and intelligent chunking for long-form TTS conversion."""

import re

import config


class TextProcessor:
    """Prepares and splits long text into TTS-friendly chunks without losing content."""

    def normalize_text(self, text: str) -> str:
        """Clean control characters and normalize line endings while preserving paragraphs."""
        cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
        cleaned = re.sub(r"[ \t]+", " ", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip()

    def split_paragraphs(self, text: str) -> list[str]:
        """Split normalized text into non-empty paragraphs."""
        normalized = self.normalize_text(text)
        if not normalized:
            return []
        return [p.strip() for p in normalized.split("\n\n") if p.strip()]

    def chunk_text(self, text: str, max_chars: int = config.DEFAULT_CHUNK_SIZE) -> list[str]:
        """Split text into sequential chunks <= max_chars without dropping any text.

        Splits at paragraph boundaries first, then sentence boundaries, and finally
        word boundaries if a single sentence exceeds max_chars.
        """
        normalized = self.normalize_text(text)
        if not normalized:
            return []
        if len(normalized) <= max_chars:
            return [normalized]

        paragraphs = self.split_paragraphs(normalized)
        chunks: list[str] = []
        current = ""

        for para in paragraphs:
            if len(para) > max_chars:
                if current:
                    chunks.append(current)
                    current = ""
                chunks.extend(self._split_long_paragraph(para, max_chars))
                continue

            candidate = f"{current}\n\n{para}" if current else para
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = para

        if current:
            chunks.append(current)

        return chunks

    def _split_long_paragraph(self, paragraph: str, max_chars: int) -> list[str]:
        """Split an oversized paragraph by sentences, falling back to word boundaries."""
        sentences = re.split(r"(?<=[.!?])\s+", paragraph)
        chunks: list[str] = []
        current = ""

        for sentence in sentences:
            if len(sentence) > max_chars:
                if current:
                    chunks.append(current)
                    current = ""
                chunks.extend(self._split_by_words(sentence, max_chars))
                continue

            candidate = f"{current} {sentence}".strip() if current else sentence
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = sentence

        if current:
            chunks.append(current)
        return chunks

    def _split_by_words(self, text: str, max_chars: int) -> list[str]:
        """Split a single long sentence on word boundaries (or hard slice for giant tokens)."""
        words = text.split(" ")
        chunks: list[str] = []
        current = ""

        for word in words:
            if len(word) > max_chars:
                if current:
                    chunks.append(current)
                    current = ""
                for i in range(0, len(word), max_chars):
                    chunks.append(word[i : i + max_chars])
                continue

            candidate = f"{current} {word}".strip() if current else word
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = word

        if current:
            chunks.append(current)
        return chunks
