"""Settings page for Appearance, Default Audio Preferences, Storage Management, and Help."""

from nicegui import ui

import config
from database.db import DatabaseManager
from services.audio_processor import AudioProcessor
from services.audiobook_manager import AudiobookManager
from ui.layout import create_app_shell
from ui.styles import notify_info, notify_success
from utils.file_manager import clear_temp_files, get_storage_stats
from utils.helpers import format_file_size


def register_settings_page(db: DatabaseManager, manager: AudiobookManager) -> None:
    """Register the '/settings' route."""

    @ui.page("/settings")
    def settings_page() -> None:
        container, set_theme = create_app_shell(db, "/settings", "Settings", return_theme_controls=True)
        current = db.get_all_settings()

        with container:
            ui.label("Settings & Preferences").classes("text-2xl font-bold")

            with ui.row().classes("w-full gap-6 items-start flex-wrap lg:flex-nowrap"):
                # Left Column: Appearance & Default Audio Settings
                with ui.column().classes("flex-1 min-w-[300px] gap-4"):
                    with ui.card().classes(
                        "w-full p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                        "border border-slate-200 dark:border-slate-700/70 gap-4"
                    ):
                        ui.label("Appearance").classes("text-base font-bold")
                        theme_radio = ui.radio(
                            options={"light": "Light Mode", "dark": "Dark Mode"},
                            value=current.get("theme", "light"),
                        ).props("inline")

                        def apply_theme() -> None:
                            val = theme_radio.value
                            set_theme(val == "dark")
                            notify_success(f"Switched to {val.title()} Mode.")

                        theme_radio.on_value_change(lambda _: apply_theme())

                    with ui.card().classes(
                        "w-full p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                        "border border-slate-200 dark:border-slate-700/70 gap-4"
                    ):
                        ui.label("Default Audio Settings").classes("text-base font-bold")

                        engine_opts = {e.engine_id: e.display_name for e in manager.registry.list_engines()}
                        def_engine = ui.select(
                            options=engine_opts,
                            value=current.get("default_engine", config.DEFAULT_ENGINE),
                            label="Default TTS Engine",
                        ).props("outlined dense").classes("w-full")

                        def_lang = ui.input(
                            label="Default Language / Locale",
                            value=current.get("default_language", config.DEFAULT_LANGUAGE),
                        ).props("outlined dense").classes("w-full")

                        def_voice = ui.input(
                            label="Default Voice ID",
                            value=current.get("default_voice", config.DEFAULT_VOICE),
                        ).props("outlined dense").classes("w-full")

                        def_speed = ui.number(
                            label="Default Speaking Speed (0.5x - 2.0x)",
                            value=float(current.get("default_speed", config.DEFAULT_SPEED)),
                            min=0.5,
                            max=2.0,
                            step=0.05,
                        ).props("outlined dense").classes("w-full")

                        def_fmt = ui.select(
                            options={"mp3": "MP3", "wav": "WAV"},
                            value=current.get("default_format", config.DEFAULT_FORMAT),
                            label="Default Output Format",
                        ).props("outlined dense").classes("w-full")

                        def_vol = ui.slider(
                            min=10,
                            max=100,
                            step=5,
                            value=int(current.get("default_volume", config.DEFAULT_VOLUME)),
                        ).classes("w-full")
                        ui.label("Default Volume (%)").classes("text-xs text-slate-500 -mt-2")

                        def save_audio_defaults() -> None:
                            db.set_setting("default_engine", def_engine.value)
                            db.set_setting("default_language", (def_lang.value or config.DEFAULT_LANGUAGE).strip())
                            db.set_setting("default_voice", (def_voice.value or config.DEFAULT_VOICE).strip())
                            db.set_setting("default_speed", str(def_speed.value or 1.0))
                            db.set_setting("default_format", def_fmt.value)
                            db.set_setting("default_volume", str(int(def_vol.value)))
                            notify_success("Default audio settings saved.")

                        ui.button("Save Defaults", icon="save", on_click=save_audio_defaults).props(
                            "unelevated rounded color=primary"
                        ).classes("self-end")

                # Right Column: Storage & Application Info
                with ui.column().classes("w-full lg:w-96 gap-4"):
                    with ui.card().classes(
                        "w-full p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                        "border border-slate-200 dark:border-slate-700/70 gap-3"
                    ):
                        ui.label("Storage Management").classes("text-base font-bold")
                        storage_box = ui.column().classes("w-full gap-1.5 text-sm")

                        def refresh_storage() -> None:
                            st = get_storage_stats()
                            db_stats = db.get_dashboard_stats()
                            storage_box.clear()
                            with storage_box:
                                rows = [
                                    ("Saved Audiobooks", str(db_stats["total_audiobooks"])),
                                    ("Audiobooks Size", format_file_size(st["audiobooks_bytes"])),
                                    ("Chapters Size", format_file_size(st["chapters_bytes"])),
                                    ("Temporary Files", f"{st['temp_files']} ({format_file_size(st['temp_bytes'])})"),
                                    ("Total Storage Used", format_file_size(st["total_bytes"])),
                                ]
                                for k, v in rows:
                                    with ui.row().classes("w-full justify-between text-xs py-1 border-b border-slate-100 dark:border-slate-700/60"):
                                        ui.label(k).classes("text-slate-500")
                                        ui.label(v).classes("font-semibold")

                        refresh_storage()

                        with ui.row().classes("w-full justify-between gap-2 pt-2"):
                            def clear_temp() -> None:
                                cnt, freed = clear_temp_files()
                                notify_info(f"Removed {cnt} temporary file(s), freed {format_file_size(freed)}.")
                                refresh_storage()

                            ui.button("Clear Temp Files", icon="cleaning_services", on_click=clear_temp).props(
                                "outline rounded color=warning size=sm"
                            )
                            ui.button("Manage Library", icon="folder_open", on_click=lambda: ui.navigate.to("/library")).props(
                                "flat rounded color=primary size=sm"
                            )

                    with ui.card().classes(
                        "w-full p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                        "border border-slate-200 dark:border-slate-700/70 gap-2"
                    ):
                        ui.label("Application & System Info").classes("text-base font-bold")
                        ffmpeg_ok = AudioProcessor.is_ffmpeg_available()
                        ui.label(f"{config.APP_NAME} v{config.APP_VERSION}").classes("text-sm font-semibold text-indigo-600 dark:text-indigo-400")
                        ui.label(
                            f"FFmpeg Status: {'Installed (Full MP3/WAV conversion enabled)' if ffmpeg_ok else 'Not Detected (Native MP3/WAV supported)'}"
                        ).classes("text-xs text-slate-600 dark:text-slate-300")
                        ui.separator().classes("my-2")
                        ui.label("Quick Help").classes("text-sm font-bold")
                        ui.label(
                            "1. Use Text to Audio to type/paste content or Upload Document for TXT, PDF, and DOCX files.\n"
                            "2. Add 'Chapter 1: Title' or '=== Title ===' on its own line to split chapters.\n"
                            "3. Edge TTS provides natural online neural voices (MP3). pyttsx3 works offline (WAV)."
                        ).classes("text-xs text-slate-500 dark:text-slate-400 whitespace-pre-line")
