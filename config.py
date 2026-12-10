"""Application configuration and directory paths for Text to Audiobook Maker."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

STORAGE_DIR = BASE_DIR / "storage"
AUDIOBOOKS_DIR = STORAGE_DIR / "audiobooks"
CHAPTERS_DIR = STORAGE_DIR / "chapters"
TEMP_DIR = STORAGE_DIR / "temp"

LOGS_DIR = BASE_DIR / "logs"
LOG_FILE = LOGS_DIR / "app.log"

ASSETS_DIR = BASE_DIR / "assets"
IMAGES_DIR = ASSETS_DIR / "images"
ICONS_DIR = ASSETS_DIR / "icons"

DB_PATH = STORAGE_DIR / "audiobooks.db"

APP_NAME = "Text to Audiobook Maker"
APP_VERSION = "1.0.0"
APP_TAGLINE = "Convert written text and documents into natural-sounding audiobooks"

# Upload & validation settings
MAX_UPLOAD_SIZE_MB = 25
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024
ALLOWED_EXTENSIONS = {".txt", ".pdf", ".docx"}
MIN_TEXT_LENGTH = 1
MAX_TEXT_LENGTH = 500_000

# TTS & Audio processing defaults
DEFAULT_ENGINE = "edge-tts"
DEFAULT_VOICE = "en-US-AriaNeural"
DEFAULT_LANGUAGE = "en-US"
DEFAULT_SPEED = 1.0
DEFAULT_PITCH = 0
DEFAULT_VOLUME = 100
DEFAULT_FORMAT = "mp3"
DEFAULT_CHUNK_SIZE = 2200
MAX_RETRY_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 1.5
DEFAULT_PARAGRAPH_PAUSE_MS = 350
DEFAULT_CHAPTER_PAUSE_MS = 1000

SUPPORTED_SPEEDS = [0.75, 1.0, 1.25, 1.5, 1.75, 2.0]
SUPPORTED_FORMATS = ["mp3", "wav"]


def ensure_directories() -> None:
    """Create all required application directories if they do not exist."""
    for directory in (
        STORAGE_DIR,
        AUDIOBOOKS_DIR,
        CHAPTERS_DIR,
        TEMP_DIR,
        LOGS_DIR,
        ASSETS_DIR,
        IMAGES_DIR,
        ICONS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


ensure_directories()
