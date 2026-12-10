"""Tests for TXT, PDF, and DOCX document extraction and error handling."""

from io import BytesIO
from docx import Document as DocxDocument
import pytest

from services.document_reader import DocumentReadError, DocumentReader
from utils.validators import ValidationError


def test_read_txt_file():
    reader = DocumentReader()
    doc = reader.read_bytes("sample.txt", "Hello from a text file.\nSecond line.".encode("utf-8"))
    assert doc.file_format == "txt"
    assert doc.word_count == 7
    assert "Hello from a text file." in doc.text


def test_read_docx_file():
    buf = BytesIO()
    docx = DocxDocument()
    docx.add_paragraph("Chapter 1: Introduction")
    docx.add_paragraph("This is a Word document test.")
    docx.save(buf)

    reader = DocumentReader()
    doc = reader.read_bytes("notes.docx", buf.getvalue())
    assert doc.file_format == "docx"
    assert "Chapter 1: Introduction" in doc.text
    assert doc.word_count >= 8


def test_read_pdf_file_and_corrupted_pdf():
    # Minimal valid PDF with selectable text
    pdf_bytes = (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        b"4 0 obj << /Length 44 >> stream\n"
        b"BT /F1 12 Tf 20 100 Td (Hello PDF World) Tj ET\n"
        b"endstream endobj\n"
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n"
        b"0000000058 00000 n \n0000000115 00000 n \n"
        b"0000000241 00000 n \n0000000335 00000 n \n"
        b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n405\n%%EOF"
    )
    reader = DocumentReader()
    doc = reader.read_bytes("sample.pdf", pdf_bytes)
    assert doc.file_format == "pdf"
    assert doc.page_count == 1
    assert "Hello PDF World" in doc.text

    with pytest.raises(DocumentReadError):
        reader.read_bytes("broken.pdf", b"not a valid pdf")


def test_empty_and_unsupported_documents():
    reader = DocumentReader()
    with pytest.raises(ValidationError):
        reader.read_bytes("empty.txt", b"")
    with pytest.raises(DocumentReadError):
        reader.read_bytes("whitespace.txt", b"   \n\t  ")
    with pytest.raises(ValidationError):
        reader.read_bytes("image.png", b"\x89PNG\r\n\x1a\n")
