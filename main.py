"""Main entry point for Text to Audiobook Maker (NiceGUI Application)."""

from nicegui import app, ui

import config
from database.db import DatabaseManager
from services.audiobook_manager import AudiobookManager
from ui.converter import register_converter_page
from ui.dashboard import register_dashboard_page
from ui.history import register_history_page
from ui.library import register_library_page
from ui.player import register_player_page
from ui.settings import register_settings_page
from ui.upload import register_upload_page
from utils.logger import get_logger

logger = get_logger("main")


def create_app() -> tuple[DatabaseManager, AudiobookManager]:
    """Initialize directories, database, services, static routes, and NiceGUI pages."""
    config.ensure_directories()

    db = DatabaseManager(config.DB_PATH)
    manager = AudiobookManager(db=db)

    # Serve generated audio files and assets safely to the browser
    app.add_static_files("/media/audiobooks", str(config.AUDIOBOOKS_DIR))
    app.add_static_files("/media/chapters", str(config.CHAPTERS_DIR))
    app.add_static_files("/media/temp", str(config.TEMP_DIR))
    app.add_static_files("/assets", str(config.ASSETS_DIR))

    # Register all pages
    register_dashboard_page(db, manager)
    register_converter_page(db, manager)
    register_upload_page(db)
    register_library_page(db, manager)
    register_player_page(db)
    register_history_page(db)
    register_settings_page(db, manager)

    logger.info("%s v%s initialized.", config.APP_NAME, config.APP_VERSION)
    return db, manager


create_app()

if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        title=config.APP_NAME,
        port=8080,
        reload=False,
        storage_secret="text-to-audiobook-maker-local-secret",
    )
