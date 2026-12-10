"""Tests for input, file, and security validators."""

import pytest

import config
from utils.validators import (
    ValidationError,
    sanitize_filename,
    validate_audio_format,
    validate_speed,
    validate_text_input,
    validate_title,
    validate_uploaded_file,
)


def test_validate_text_input_valid():
    assert validate_text_input("  Hello audiobook world.  ") == "Hello audiobook world."


def test_validate_text_input_empty():
    with pytest.raises(ValidationError):
        validate_text_input("   ")
    with pytest.raises(ValidationError):
        validate_text_input(None)


def test_validate_uploaded_file_supported():
    assert validate_uploaded_file("book.txt", 1024) == ".txt"
    assert validate_uploaded_file("report.PDF", 2048) == ".pdf"
    assert validate_uploaded_file("notes.docx", 512) == ".docx"


def test_validate_uploaded_file_unsupported_and_empty():
    with pytest.raises(ValidationError):
        validate_uploaded_file("script.exe", 100)
    with pytest.raises(ValidationError):
        validate_uploaded_file("empty.txt", 0)
    with pytest.raises(ValidationError):
        validate_uploaded_file("huge.pdf", config.MAX_UPLOAD_SIZE_BYTES + 1)


def test_sanitize_filename_prevents_traversal():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("my:book*title?.pdf") == "my_book_title"


def test_validate_speed_and_format():
    assert validate_speed(1.25) == 1.25
    with pytest.raises(ValidationError):
        validate_speed(5.0)
    assert validate_audio_format("MP3") == "mp3"
    assert validate_audio_format(".wav") == "wav"
    with pytest.raises(ValidationError):
        validate_audio_format("ogg")


def test_validate_title_fallback():
    assert validate_title("   ") == "Untitled Audiobook"
    assert validate_title("  My   Book ") == "My Book"
