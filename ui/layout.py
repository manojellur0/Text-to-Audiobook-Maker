"""Shared application shell with responsive sidebar navigation, header, and dark mode."""

from nicegui import ui

import config
from database.db import DatabaseManager
from ui.styles import inject_styles

NAV_ITEMS = [
    ("Dashboard", "/", "dashboard"),
    ("Text to Audio", "/convert", "record_voice_over"),
    ("Upload Document", "/upload", "upload_file"),
    ("Audiobook Library", "/library", "library_music"),
    ("Audio Player", "/player", "play_circle"),
    ("Generation History", "/history", "history"),
    ("Settings", "/settings", "settings"),
]


def create_app_shell(
    db: DatabaseManager,
    active_path: str,
    page_title: str,
    return_theme_controls: bool = False,
):
    """Render the shared header, left navigation drawer, and return the main content container."""
    inject_styles()

    saved_theme = db.get_setting("theme", "light")
    dark = ui.dark_mode(value=(saved_theme == "dark"))

    def set_theme(is_dark: bool) -> None:
        dark.set_value(is_dark)
        db.set_setting("theme", "dark" if is_dark else "light")
        theme_btn.props(f"icon={'light_mode' if is_dark else 'dark_mode'}")
        ui.run_javascript(
            f"document.documentElement.classList.toggle('dark', {'true' if is_dark else 'false'});"
        )

    def toggle_theme() -> None:
        set_theme(not bool(dark.value))

    with ui.left_drawer(value=True).classes("app-drawer p-3").props("width=250 breakpoint=900") as drawer:
        with ui.column().classes("w-full gap-1.5 mt-2"):
            ui.label("NAVIGATION").classes(
                "text-[11px] font-semibold tracking-wider text-slate-400 px-3 pb-1"
            )
            for label, path, icon_name in NAV_ITEMS:
                is_active = active_path == path or (path != "/" and active_path.startswith(path))
                btn_classes = (
                    "w-full justify-start nav-item px-3 py-2.5 font-medium "
                    + (
                        "bg-indigo-600 text-white shadow-sm"
                        if is_active
                        else "text-slate-700 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-slate-800"
                    )
                )
                ui.button(
                    label,
                    icon=icon_name,
                    on_click=lambda p=path: ui.navigate.to(p),
                ).props("flat no-caps align=left").classes(btn_classes)

        ui.space()
        with ui.card().classes(
            "w-full p-3 rounded-xl bg-indigo-50/80 dark:bg-indigo-950/50 "
            "border border-indigo-100 dark:border-indigo-900/60 shadow-none"
        ):
            ui.label(f"v{config.APP_VERSION}").classes("text-xs font-semibold text-indigo-600 dark:text-indigo-400")
            ui.label("Edge TTS + Offline SAPI5").classes("text-[11px] text-slate-500 dark:text-slate-400")

    with ui.header(elevated=False, bordered=False).classes(
        "app-header items-center justify-between px-4 md:px-6 py-2.5"
    ):
        with ui.row().classes("items-center gap-3 no-wrap"):
            ui.button(icon="menu", on_click=lambda: drawer.toggle()).props("flat round dense").classes(
                "text-slate-700 dark:text-slate-200"
            )
            ui.image("/assets/icons/logo.svg").classes("w-8 h-8 rounded-lg shrink-0")
            with ui.column().classes("gap-0 min-w-0"):
                ui.label(config.APP_NAME).classes(
                    "text-base md:text-lg font-bold leading-tight truncate"
                )
                ui.label(page_title).classes(
                    "text-xs text-slate-500 dark:text-slate-400 hidden sm:block"
                )

        with ui.row().classes("items-center gap-2 no-wrap"):
            ui.button(
                "New Audiobook",
                icon="add",
                on_click=lambda: ui.navigate.to("/convert"),
            ).props("unelevated rounded color=primary size=sm").classes("hidden sm:flex")
            theme_btn = (
                ui.button(
                    icon="light_mode" if dark.value else "dark_mode",
                    on_click=toggle_theme,
                )
                .props("flat round dense")
                .classes("text-slate-700 dark:text-slate-200")
                .tooltip("Toggle Light / Dark Mode")
            )

    main_container = ui.column().classes(
        "w-full max-w-7xl mx-auto p-4 md:p-6 gap-6"
    )
    if return_theme_controls:
        return main_container, set_theme
    return main_container
