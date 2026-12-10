# Text to Audiobook Maker

A complete, modern Python web application built with **NiceGUI** that converts written text and uploaded documents (TXT, PDF, DOCX) into natural-sounding audiobooks with chapter detection, real-time generation progress, browser-based playback, and SQLite library management.

---

## Project Overview

**Text to Audiobook Maker** is an end-to-end audiobook generation and management platform. Users can type or paste text directly, or upload documents, customize speech parameters using real voices from **Microsoft Edge TTS** (online neural voices) or **pyttsx3** (offline SAPI5 voices), monitor chunked generation progress, listen in an integrated browser audio player with chapter navigation and playback speed controls, and organize or export their audiobook library.

---

## Problem Statement

Reading long-form documents, study notes, articles, or e-books on screens for extended periods causes eye strain and limits multitasking. Existing online TTS tools often impose strict character limits, lack document parsing, lose formatting across long texts, or fail to organize generated audio into chapters and a searchable library.

---

## Objectives

- Provide a responsive, SaaS-grade NiceGUI web interface with Light and Dark modes.
- Support direct text input as well as automated text extraction from **TXT**, **PDF**, and **DOCX** files (including graceful handling of scanned PDFs requiring OCR).
- Implement a modular TTS engine architecture supporting both natural online neural voices (**Edge TTS**) and offline synthesis (**pyttsx3**).
- Handle long documents reliably via paragraph/sentence-aware chunking, automatic retries, and seamless audio assembly.
- Offer an in-browser audiobook player with chapter navigation, seek controls, volume, and variable playback speeds (`0.75x` to `2.0x`).
- Persist audiobooks, chapters, generation history, and user preferences in **SQLite**.

---

## Key Features

- **Dashboard**: Live statistics (total audiobooks, total audio duration, documents converted, recent generations), quick actions, and recent audiobooks with one-click play, download, and delete.
- **Text-to-Audio Converter**: Rich text editor with live word/character counters, estimated reading duration, chapter marker insertion, real voice discovery (language, accent, gender, and style), speed/pitch/volume sliders, voice preview, and pause/resume/stop controls.
- **Document Upload & Extraction**: Drag-and-drop upload for `.txt`, `.pdf`, and `.docx` files with size/format validation, page/word/character metrics, scanned-PDF detection, and editable extracted text.
- **Intelligent Chunking & Chapters**: Automatic chapter heading detection (`Chapter 1`, `Part II`, `# Heading`, `=== Custom ===`), per-chapter audio files, and combined audiobook output with configurable paragraph and chapter pauses.
- **Browser Audiobook Player**: HTML5 audio playback with Play/Pause/Resume/Stop, `-15s`/`+15s` seek, interactive progress scrubber, volume control, `0.75x`–`2.0x` playback speeds, and chapter list navigation.
- **Audiobook Library & History**: Search by title, document, voice, language, or date; filter by format/language/voice/status; sort by newest, oldest, alphabetical, or duration; rename, delete, download audio/chapters/text/metadata JSON, and export generation history as CSV.
- **Settings**: Persistent Light/Dark theme, default TTS engine/voice/language/speed/format/volume, storage usage overview, and temporary file cleanup.

---

## Technologies Used

- **Language**: Python 3.11+
- **Frontend / Web Framework**: NiceGUI, HTML5, CSS3, JavaScript
- **Text-to-Speech**: `edge-tts` (Online Neural TTS), `pyttsx3` (Offline System TTS)
- **Document Processing**: `pypdf`, `python-docx`
- **Audio Processing**: `pydub`, FFmpeg (optional for cross-format conversion), Python `wave`
- **Database**: SQLite3
- **Testing**: `pytest`, `pytest-asyncio`

---

## Project Folder Structure

```text
Text to Audiobook Maker/
│
├── main.py
├── config.py
├── requirements.txt
├── README.md
│
├── database/
│   ├── db.py
│   └── models.py
│
├── ui/
│   ├── layout.py
│   ├── styles.py
│   ├── dashboard.py
│   ├── converter.py
│   ├── upload.py
│   ├── library.py
│   ├── player.py
│   ├── history.py
│   └── settings.py
│
├── services/
│   ├── tts_engine.py
│   ├── text_processor.py
│   ├── document_reader.py
│   ├── audio_processor.py
│   ├── chapter_detector.py
│   └── audiobook_manager.py
│
├── utils/
│   ├── validators.py
│   ├── file_manager.py
│   ├── logger.py
│   └── helpers.py
│
├── assets/
│   ├── images/
│   └── icons/
│
├── storage/
│   ├── audiobooks/
│   ├── chapters/
│   └── temp/
│
├── logs/
│
└── tests/
    ├── test_tts.py
    ├── test_document_reader.py
    ├── test_audio_processor.py
    ├── test_database.py
    └── test_validators.py
```

---

## Installation Instructions (Windows PowerShell)

1. **Open PowerShell and navigate to the project directory:**
   ```powershell
   cd "c:\Users\sanja\Downloads\Text to Audiobook Maker"
   ```

2. **Create a Python virtual environment:**
   ```powershell
   python -m venv venv
   ```

3. **Activate the virtual environment:**
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
   *(If script execution is restricted, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once.)*

4. **Install all required dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

5. *(Optional)* **Install FFmpeg** for cross-format MP3/WAV conversion:
   ```powershell
   winget install Gyan.FFmpeg
   ```
   *(Without FFmpeg, Edge TTS natively generates MP3 and pyttsx3 natively generates WAV.)*

---

## How to Run the Application

With the virtual environment activated:

```powershell
python main.py
```

Then open your browser and navigate to:

```text
http://localhost:8080
```

---

## Screenshots

- **Dashboard**: Overview cards, quick actions, and recent audiobooks list.
- **Text-to-Audio Converter**: Editor, live counters, voice selector, and real-time progress bar.
- **Document Upload**: Drag-and-drop zone with extracted text preview and editor.
- **Audiobook Player**: Interactive scrubber, speed controls (`0.75x`–`2.0x`), and chapter sidebar.
- **Audiobook Library & History**: Searchable card grid, metadata/chapter modal, and CSV export.

---

## Testing Instructions

Run the automated test suite using `pytest`:

```powershell
pytest -v
```

The test suite covers input/file validation, TXT/PDF/DOCX extraction, corrupted/empty/unsupported file handling, SQLite CRUD and search, native WAV/MP3 audio assembly, missing-FFmpeg error handling, long-text chunking, chapter generation, and TTS retry/failure recovery.

---

## Future Enhancements

- Built-in OCR (e.g., Tesseract / EasyOCR) for scanned image-only PDFs.
- Multi-speaker dialogue assignment for dramatic readings.
- Background music / ambient soundscape mixing.
- EPUB and Markdown file import support.

---

## Author Information

Developed as a complete Python Academic & Productivity Project — **Text to Audiobook Maker**.
