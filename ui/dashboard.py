"""Dashboard page with welcome banner, live statistics, quick actions, and recent audiobooks."""

from pathlib import Path
from nicegui import ui

import config
from database.db import DatabaseManager
from services.audiobook_manager import AudiobookManager
from ui.layout import create_app_shell
from ui.styles import notify_error, notify_success
from utils.helpers import format_duration, format_file_size, format_timestamp


def register_dashboard_page(db: DatabaseManager, manager: AudiobookManager) -> None:
    """Register the '/' dashboard route."""

    @ui.page("/")
    def dashboard_page() -> None:
        container = create_app_shell(db, "/", "Dashboard")

        with container:
            # Welcome Hero Section
            with ui.card().classes(
                "w-full gradient-hero text-white rounded-2xl p-6 md:p-8 shadow-lg border-0"
            ):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-4"):
                    with ui.row().classes("items-center gap-4"):
                        ui.image("/assets/icons/logo.svg").classes(
                            "w-14 h-14 rounded-2xl shadow-md bg-white/10 p-1"
                        )
                        with ui.column().classes("gap-1"):
                            ui.label(f"Welcome to {config.APP_NAME}").classes(
                                "text-2xl md:text-3xl font-extrabold tracking-tight"
                            )
                            ui.label(
                                "Transform written text, PDFs, and Word documents into natural-sounding audiobooks."
                            ).classes("text-indigo-100 text-sm md:text-base")

                    ui.button(
                        "Create New Audiobook",
                        icon="add_circle",
                        on_click=lambda: ui.navigate.to("/convert"),
                    ).props("unelevated rounded size=lg no-caps").classes(
                        "!bg-white !text-indigo-700 font-semibold px-5 hover:!bg-indigo-50 shadow-sm"
                    )

            # Statistics Cards
            stats_container = ui.element("div").classes(
                "w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
            )

            # Quick Actions
            ui.label("Quick Actions").classes(
                "text-lg font-bold text-slate-800 dark:text-slate-100 mt-1"
            )
            with ui.element("div").classes("w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"):
                actions = [
                    (
                        "Convert Text to Audio",
                        "Type or paste text and synthesize speech",
                        "record_voice_over",
                        "bg-indigo-500",
                        "/convert",
                    ),
                    (
                        "Upload Document",
                        "Extract & convert TXT, PDF, or DOCX files",
                        "upload_file",
                        "bg-violet-500",
                        "/upload",
                    ),
                    (
                        "Audiobook Library",
                        "Browse, play, rename, and download audio",
                        "library_music",
                        "bg-emerald-500",
                        "/library",
                    ),
                    (
                        "Generation History",
                        "Inspect past conversions and regenerate",
                        "history",
                        "bg-amber-500",
                        "/history",
                    ),
                ]
                for title, desc, icon_name, color_cls, route in actions:
                    with (
                        ui.card()
                        .classes(
                            "app-card p-4 cursor-pointer bg-white dark:bg-slate-800/80 "
                            "border border-slate-200 dark:border-slate-700/70"
                        )
                        .on("click", lambda r=route: ui.navigate.to(r))
                    ):
                        with ui.row().classes("items-start gap-3 no-wrap"):
                            with ui.element("div").classes(
                                f"{color_cls} text-white p-2.5 rounded-xl flex items-center justify-center shrink-0"
                            ):
                                ui.icon(icon_name, size="22px")
                            with ui.column().classes("gap-0.5"):
                                ui.label(title).classes("font-semibold text-sm text-slate-800 dark:text-slate-100")
                                ui.label(desc).classes("text-xs text-slate-500 dark:text-slate-400")

            # Recent Audiobooks
            with ui.row().classes("w-full items-center justify-between mt-2"):
                ui.label("Recent Audiobooks").classes("text-lg font-bold text-slate-800 dark:text-slate-100")
                ui.button(
                    "View All",
                    icon="arrow_forward",
                    on_click=lambda: ui.navigate.to("/library"),
                ).props("flat no-caps color=primary size=sm")

            recent_container = ui.column().classes("w-full gap-3")

            def render_dynamic_sections() -> None:
                stats = db.get_dashboard_stats()
                recent = db.list_audiobooks(sort_by="newest", limit=5)

                stats_container.clear()
                with stats_container:
                    cards = [
                        ("Total Audiobooks", str(stats["total_audiobooks"]), "headphones", "text-indigo-600 dark:text-indigo-400"),
                        ("Total Audio Duration", format_duration(stats["total_duration"]), "schedule", "text-violet-600 dark:text-violet-400"),
                        ("Documents Converted", str(stats["docs_converted"]), "description", "text-emerald-600 dark:text-emerald-400"),
                        ("Recent Generations", str(len(recent)), "auto_awesome", "text-amber-600 dark:text-amber-400"),
                    ]
                    for label, val, icon_name, icon_color in cards:
                        with ui.card().classes(
                            "stat-card p-5 bg-white dark:bg-slate-800/80 "
                            "border border-slate-200 dark:border-slate-700/70"
                        ):
                            with ui.row().classes("w-full items-center justify-between"):
                                with ui.column().classes("gap-1"):
                                    ui.label(label).classes("text-xs font-medium text-slate-500 dark:text-slate-400")
                                    ui.label(val).classes("text-2xl font-extrabold text-slate-800 dark:text-slate-100")
                                ui.icon(icon_name, size="30px").classes(icon_color)

                recent_container.clear()
                with recent_container:
                    if not recent:
                        with ui.card().classes(
                            "w-full p-8 items-center text-center bg-white dark:bg-slate-800/60 "
                            "border border-dashed border-slate-300 dark:border-slate-700 rounded-2xl"
                        ):
                            ui.icon("library_music", size="42px").classes("text-slate-400 mb-2")
                            ui.label("No audiobooks generated yet").classes("font-semibold text-slate-700 dark:text-slate-200")
                            ui.label("Start by converting text or uploading a TXT, PDF, or DOCX document.").classes(
                                "text-sm text-slate-500 dark:text-slate-400 mb-3"
                            )
                            ui.button(
                                "Create First Audiobook",
                                icon="add",
                                on_click=lambda: ui.navigate.to("/convert"),
                            ).props("unelevated rounded color=primary")
                        return

                    for ab in recent:
                        with ui.card().classes(
                            "app-card w-full p-4 bg-white dark:bg-slate-800/80 "
                            "border border-slate-200 dark:border-slate-700/70"
                        ):
                            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                                with ui.row().classes("items-center gap-3 min-w-0"):
                                    ui.icon("graphic_eq", size="28px").classes("text-indigo-500 shrink-0")
                                    with ui.column().classes("gap-0.5 min-w-0"):
                                        ui.label(ab.title).classes(
                                            "font-semibold text-slate-800 dark:text-slate-100 truncate"
                                        )
                                        meta = (
                                            f"{format_timestamp(ab.created_at)} · "
                                            f"{format_duration(ab.duration)} · "
                                            f"{format_file_size(ab.file_size)}"
                                        )
                                        ui.label(meta).classes("text-xs text-slate-500 dark:text-slate-400")

                                with ui.row().classes("items-center gap-2"):
                                    ui.badge(ab.format.upper(), color="indigo").props("outline")
                                    ui.button(
                                        icon="play_arrow",
                                        on_click=lambda aid=ab.audiobook_id: ui.navigate.to(f"/player/{aid}"),
                                    ).props("flat round color=primary").tooltip("Play Audiobook")

                                    def do_download(item=ab) -> None:
                                        p = Path(item.audio_path)
                                        if not p.exists():
                                            notify_error("Audio file is missing from storage.")
                                            return
                                        ui.download(str(p), filename=item.audio_filename)

                                    ui.button(
                                        icon="download",
                                        on_click=do_download,
                                    ).props("flat round color=positive").tooltip("Download")

                                    def confirm_delete(item=ab) -> None:
                                        with ui.dialog() as dlg, ui.card().classes("p-5 rounded-2xl"):
                                            ui.label("Delete Audiobook?").classes("text-lg font-bold")
                                            ui.label(
                                                f"Are you sure you want to delete '{item.title}'? This cannot be undone."
                                            ).classes("text-sm text-slate-600 dark:text-slate-300 my-2")
                                            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                                                ui.button("Cancel", on_click=dlg.close).props("flat")

                                                def perform_delete() -> None:
                                                    if manager.delete_audiobook_with_files(item.audiobook_id):
                                                        notify_success(f"Deleted '{item.title}'.")
                                                        dlg.close()
                                                        render_dynamic_sections()
                                                    else:
                                                        notify_error("Could not delete audiobook.")
                                                        dlg.close()

                                                ui.button("Delete", color="negative", on_click=perform_delete).props("unelevated")
                                        dlg.open()

                                    ui.button(
                                        icon="delete_outline",
                                        on_click=confirm_delete,
                                    ).props("flat round color=negative").tooltip("Delete")

            render_dynamic_sections()
