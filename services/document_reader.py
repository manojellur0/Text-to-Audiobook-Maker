"""Document text extraction service for TXT, PDF, and DOCX files."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

from utils.helpers import count_characters, count_words
from utils.logger import get_logger
from utils.validators import validate_uploaded_file

logger = get_logger("document_reader")


class DocumentReadError(Exception):
    """Raised when a document cannot be read or contains no extractable text."""


@dataclass
class ExtractedDocument:
    """Result of extracting text and metadata from an uploaded document."""

    filename: str
    file_format: str
    text: str
    page_count: int | None
    word_count: int
    char_count: int
    warning: str = ""


class DocumentReader:
    """Extracts text and metadata from TXT, PDF, and DOCX documents."""

    def read_bytes(self, filename: str, data: bytes) -> ExtractedDocument:
        """Extract text from raw uploaded bytes."""
        ext = validate_uploaded_file(filename, len(data))

        if ext == ".txt":
            text, page_count, warning = self._read_txt(data)
        elif ext == ".pdf":
            text, page_count, warning = self._read_pdf(data)
        elif ext == ".docx":
            text, page_count, warning = self._read_docx(data)
        else:
            raise DocumentReadError(f"Unsupported file extension: {ext}")

        cleaned = text.strip()
        if not cleaned:
            if ext == ".pdf":
                raise DocumentReadError(
                    "No selectable text was found in this PDF. It appears to be a scanned "
                    "or image-only PDF, which requires OCR before it can be converted to audio."
                )
            raise DocumentReadError("The uploaded document contains no readable text.")

        return ExtractedDocument(
            filename=Path(filename).name,
            file_format=ext.lstrip("."),
            text=cleaned,
            page_count=page_count,
            word_count=count_words(cleaned),
            char_count=count_characters(cleaned),
            warning=warning,
        )

    def read_file(self, file_path: Path | str) -> ExtractedDocument:
        """Extract text from a file path on disk."""
        path = Path(file_path)
        if not path.exists() or not path.is_file():
            raise DocumentReadError(f"File not found: {path.name}")
        return self.read_bytes(path.name, path.read_bytes())

    def _read_txt(self, data: bytes) -> tuple[str, int | None, str]:
        for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                return data.decode(encoding), None, ""
            except UnicodeDecodeError:
                continue
        raise DocumentReadError("Unable to decode TXT file. Please ensure it uses UTF-8 or standard text encoding.")

    def _read_pdf(self, data: bytes) -> tuple[str, int | None, str]:
        try:
            reader = PdfReader(BytesIO(data))
        except Exception as exc:
            logger.error("Corrupted or unreadable PDF: %s", exc)
            raise DocumentReadError(
                "Could not open the PDF file. It may be corrupted, encrypted, or invalid."
            ) from exc

        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise DocumentReadError("This PDF is password-protected and cannot be read.") from exc

        pages_text: list[str] = []
        empty_pages = 0
        total_pages = len(reader.pages)

        for idx, page in enumerate(reader.pages):
            try:
                page_txt = (page.extract_text() or "").strip()
            except Exception as exc:
                logger.warning("Failed to extract text from PDF page %d: %s", idx + 1, exc)
                page_txt = ""
            if not page_txt:
                empty_pages += 1
            else:
                pages_text.append(page_txt)

        warning = ""
        if total_pages > 0 and empty_pages == total_pages:
            return "", total_pages, ""
        if empty_pages > 0:
            warning = (
                f"{empty_pages} of {total_pages} page(s) had no selectable text "
                "(possibly scanned images needing OCR)."
            )

        return "\n\n".join(pages_text), total_pages, warning

    def _read_docx(self, data: bytes) -> tuple[str, int | None, str]:
        try:
            doc = DocxDocument(BytesIO(data))
        except Exception as exc:
            logger.error("Corrupted or unreadable DOCX: %s", exc)
            raise DocumentReadError(
                "Could not open the DOCX file. It may be corrupted or not a valid Word document."
            ) from exc

        parts: list[str] = []
        for para in doc.paragraphs:
            txt = para.text.strip()
            if txt:
                parts.append(txt)

        for table in doc.tables:
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_cells:
                    parts.append(" | ".join(row_cells))

        return "\n\n".join(parts), None, ""
