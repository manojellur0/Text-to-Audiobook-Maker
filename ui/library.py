"""Audiobook Library page with search, filters, sorting, chapters, rename, delete, and exports."""

import json
from pathlib import Path
from nicegui import ui

from database.db import DatabaseManager
from database.models import Audiobook
from services.audiobook_manager import AudiobookManager
from ui.layout import create_app_shell
from ui.player import _to_media_url
from ui.styles import notify_error, notify_success, notify_warning
from utils.helpers import format_duration, format_file_size, format_timestamp
from utils.validators import validate_title


def register_library_page(db: DatabaseManager, manager: AudiobookManager) -> None:
    """Register the '/library' route."""

    @ui.page("/library")
    def library_page() -> None:
        container = create_app_shell(db, "/library", "Audiobook Library")

        with container:
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                with ui.column().classes("gap-0"):
                    ui.label("Audiobook Library").classes("text-2xl font-bold")
                    ui.label("Search, filter, play, rename, and export your generated audiobooks.").classes(
                        "text-sm text-slate-500 dark:text-slate-400"
                    )
                ui.button(
                    "New Audiobook",
                    icon="add",
                    on_click=lambda: ui.navigate.to("/convert"),
                ).props("unelevated rounded color=primary")

            # Search, Filter, and Sort Bar
            distinct = db.get_distinct_filter_values()
            lang_opts = {"all": "All Languages"} | {l: l for l in distinct["languages"]}
            voice_opts = {"all": "All Voices"} | {v: v for v in distinct["voices"]}

            with ui.card().classes(
                "w-full p-4 rounded-2xl bg-white dark:bg-slate-800/80 "
                "border border-slate-200 dark:border-slate-700/70"
            ):
                with ui.row().classes("w-full items-center gap-3 flex-wrap"):
                    search_input = ui.input(
                        placeholder="Search by title, document, voice, language, or date...",
                    ).props("outlined dense clearable").classes("flex-1 min-w-[220px]")
                    with search_input.add_slot("prepend"):
                        ui.icon("search")

                    fmt_select = ui.select(
                        options={"all": "All Formats", "mp3": "MP3", "wav": "WAV"},
                        value="all",
                        label="Format",
                    ).props("outlined dense").classes("w-32")

                    lang_select = ui.select(
                        options=lang_opts,
                        value="all",
                        label="Language",
                    ).props("outlined dense").classes("w-36")

                    voice_select = ui.select(
                        options=voice_opts,
                        value="all",
                        label="Voice",
                    ).props("outlined dense").classes("w-44")

                    date_input = ui.input(
                        label="Date (YYYY-MM-DD)",
                        placeholder="2026-12-08",
                    ).props("outlined dense clearable").classes("w-40")

                    sort_select = ui.select(
                        options={
                            "newest": "Newest First",
                            "oldest": "Oldest First",
                            "title_asc": "Alphabetical (A-Z)",
                            "longest": "Longest Duration",
                            "shortest": "Shortest Duration",
                        },
                        value="newest",
                        label="Sort By",
                    ).props("outlined dense").classes("w-44")

            # Inline Mini Audio Player Bar (hidden until user clicks quick Play)
            inline_player_card = ui.card().classes(
                "w-full p-4 rounded-2xl bg-indigo-50 dark:bg-indigo-950/40 "
                "border border-indigo-200 dark:border-indigo-800"
            )
            inline_player_card.set_visibility(False)
            with inline_player_card:
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    inline_title = ui.label("").classes("font-semibold text-sm text-indigo-800 dark:text-indigo-200")
                    inline_audio = ui.audio("").props("controls autoplay").classes("flex-1 min-w-[240px]")
                    ui.button(icon="close", on_click=lambda: inline_player_card.set_visibility(False)).props(
                        "flat round dense"
                    )

            cards_grid = ui.element("div").classes(
                "w-full grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4"
            )

            def render_library() -> None:
                books = db.list_audiobooks(
                    search=search_input.value or "",
                    fmt=fmt_select.value or "all",
                    language=lang_select.value or "all",
                    voice=voice_select.value or "all",
                    date_filter=date_input.value or "",
                    sort_by=sort_select.value or "newest",
                )
                cards_grid.clear()
                with cards_grid:
                    if not books:
                        with ui.card().classes(
                            "col-span-full p-10 items-center text-center bg-white dark:bg-slate-800/60 "
                            "border border-dashed border-slate-300 dark:border-slate-700 rounded-2xl"
                        ):
                            ui.icon("search_off", size="44px").classes("text-slate-400 mb-2")
                            ui.label("No matching audiobooks found").classes("font-semibold text-lg")
                            ui.label("Try adjusting your search query or filters, or create a new audiobook.").classes(
                                "text-sm text-slate-500 dark:text-slate-400"
                            )
                        return

                    for ab in books:
                        _render_audiobook_card(ab)

            def _render_audiobook_card(ab: Audiobook) -> None:
                with ui.card().classes(
                    "app-card p-5 bg-white dark:bg-slate-800/80 "
                    "border border-slate-200 dark:border-slate-700/70 flex flex-col justify-between gap-4"
                ):
                    with ui.column().classes("gap-2"):
                        with ui.row().classes("w-full items-start justify-between gap-2"):
                            ui.label(ab.title).classes("font-bold text-base text-slate-800 dark:text-slate-100 line-clamp-2")
                            ui.badge(ab.format.upper(), color="indigo").props("outline")

                        if ab.source_filename:
                            ui.label(f"Source: {ab.source_filename}").classes(
                                "text-xs text-slate-500 dark:text-slate-400 truncate"
                            )

                        with ui.column().classes("gap-1 text-xs text-slate-500 dark:text-slate-400 mt-1"):
                            ui.label(f"Voice: {ab.voice} ({ab.language})")
                            ui.label(
                                f"Duration: {format_duration(ab.duration)} · Size: {format_file_size(ab.file_size)} · "
                                f"Chapters: {len(ab.chapters) or 1}"
                            )
                            ui.label(f"Created: {format_timestamp(ab.created_at)}")

                    with ui.row().classes("w-full items-center justify-between pt-3 border-t border-slate-100 dark:border-slate-700/60"):
                        with ui.row().classes("items-center gap-1"):
                            def quick_play(item=ab) -> None:
                                url = _to_media_url(item.audio_path)
                                if not url or not Path(item.audio_path).exists():
                                    notify_error("Audio file is missing from storage.")
                                    return
                                inline_title.text = f"Now Playing: {item.title}"
                                inline_audio.set_source(url)
                                inline_player_card.set_visibility(True)

                            ui.button(icon="play_arrow", on_click=quick_play).props(
                                "flat round color=primary size=sm"
                            ).tooltip("Quick Play")

                            ui.button(
                                icon="open_in_new",
                                on_click=lambda aid=ab.audiobook_id: ui.navigate.to(f"/player/{aid}"),
                            ).props("flat round color=secondary size=sm").tooltip("Open Full Player")

                            def download_ab(item=ab) -> None:
                                p = Path(item.audio_path)
                                if not p.exists():
                                    notify_error("Audio file not found on disk.")
                                    return
                                ui.download(str(p), filename=item.audio_filename)

                            ui.button(icon="download", on_click=download_ab).props(
                                "flat round color=positive size=sm"
                            ).tooltip("Download Audiobook")

                        with ui.row().classes("items-center gap-1"):
                            ui.button(
                                icon="info_outline",
                                on_click=lambda item=ab: open_details_dialog(item),
                            ).props("flat round size=sm").tooltip("Details & Chapters")

                            ui.button(
                                icon="edit",
                                on_click=lambda item=ab: open_rename_dialog(item),
                            ).props("flat round size=sm").tooltip("Rename")

                            ui.button(
                                icon="delete_outline",
                                on_click=lambda item=ab: open_delete_dialog(item),
                            ).props("flat round color=negative size=sm").tooltip("Delete")

            def open_details_dialog(ab: Audiobook) -> None:
                with ui.dialog() as dlg, ui.card().classes("w-full max-w-2xl p-6 rounded-2xl gap-4"):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.label(ab.title).classes("text-xl font-bold")
                        ui.badge(ab.format.upper(), color="indigo")

                    with ui.element("div").classes("w-full grid grid-cols-2 gap-2 text-xs"):
                        meta_items = [
                            ("Audio File", ab.audio_filename),
                            ("Source File", ab.source_filename or "Direct Text Input"),
                            ("Voice", ab.voice),
                            ("Language", ab.language),
                            ("Speed", f"{ab.speed}x"),
                            ("Duration", format_duration(ab.duration)),
                            ("Size", format_file_size(ab.file_size)),
                            ("Created", format_timestamp(ab.created_at)),
                        ]
                        for k, v in meta_items:
                            with ui.row().classes("gap-1"):
                                ui.label(f"{k}:").classes("text-slate-500 font-medium")
                                ui.label(v).classes("font-semibold truncate")

                    ui.label(f"Chapters ({len(ab.chapters)})").classes("text-sm font-bold mt-2")
                    with ui.column().classes("w-full max-h-56 overflow-y-auto gap-2 soft-scroll"):
                        if not ab.chapters:
                            ui.label("No separate chapter files.").classes("text-xs text-slate-400")
                        for ch in ab.chapters:
                            with ui.row().classes(
                                "w-full items-center justify-between p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900"
                            ):
                                ui.label(f"{ch.chapter_number}. {ch.chapter_title} ({format_duration(ch.duration)})").classes(
                                    "text-xs font-medium"
                                )
                                ui.button(
                                    "Download",
                                    icon="download",
                                    on_click=lambda c=ch: ui.download(c.audio_path, filename=Path(c.audio_path).name)
                                    if Path(c.audio_path).exists()
                                    else notify_error("Chapter file missing."),
                                ).props("flat dense no-caps size=xs color=primary")

                    with ui.row().classes("w-full justify-between items-center pt-2 flex-wrap gap-2"):
                        with ui.row().classes("gap-2"):
                            def export_source_text() -> None:
                                if not ab.source_text:
                                    notify_warning("Original text is not stored for this entry.")
                                    return
                                ui.download(ab.source_text.encode("utf-8"), filename=f"{ab.title}_source.txt")

                            def export_metadata() -> None:
                                payload = {
                                    "audiobook_id": ab.audiobook_id,
                                    "title": ab.title,
                                    "source_filename": ab.source_filename,
                                    "audio_filename": ab.audio_filename,
                                    "voice": ab.voice,
                                    "language": ab.language,
                                    "speed": ab.speed,
                                    "format": ab.format,
                                    "duration_seconds": ab.duration,
                                    "file_size_bytes": ab.file_size,
                                    "created_at": ab.created_at,
                                    "chapters": [
                                        {
                                            "chapter_number": c.chapter_number,
                                            "title": c.chapter_title,
                                            "duration_seconds": c.duration,
                                        }
                                        for c in ab.chapters
                                    ],
                                }
                                ui.download(
                                    json.dumps(payload, indent=2).encode("utf-8"),
                                    filename=f"{ab.title}_metadata.json",
                                )

                            ui.button("Download Text", icon="description", on_click=export_source_text).props(
                                "outline rounded size=sm"
                            )
                            ui.button("Export Metadata", icon="data_object", on_click=export_metadata).props(
                                "outline rounded size=sm"
                            )
                        ui.button("Close", on_click=dlg.close).props("flat color=primary")
                dlg.open()

            def open_rename_dialog(ab: Audiobook) -> None:
                with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-5 rounded-2xl gap-3"):
                    ui.label("Rename Audiobook").classes("text-lg font-bold")
                    new_name_input = ui.input(label="New Title", value=ab.title).props("outlined dense").classes("w-full")
                    with ui.row().classes("w-full justify-end gap-2"):
                        ui.button("Cancel", on_click=dlg.close).props("flat")

                        def save_rename() -> None:
                            cleaned = validate_title(new_name_input.value, fallback="")
                            if not cleaned:
                                notify_error("Title cannot be empty.")
                                return
                            if db.rename_audiobook(ab.audiobook_id, cleaned):
                                notify_success("Audiobook renamed.")
                                dlg.close()
                                render_library()
                            else:
                                notify_error("Failed to rename audiobook.")

                        ui.button("Save", on_click=save_rename).props("unelevated color=primary")
                dlg.open()

            def open_delete_dialog(ab: Audiobook) -> None:
                with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-5 rounded-2xl gap-3"):
                    ui.label("Delete Audiobook?").classes("text-lg font-bold")
                    ui.label(
                        f"Are you sure you want to permanently delete '{ab.title}' and its chapter files?"
                    ).classes("text-sm text-slate-600 dark:text-slate-300")
                    with ui.row().classes("w-full justify-end gap-2"):
                        ui.button("Cancel", on_click=dlg.close).props("flat")

                        def do_delete() -> None:
                            if manager.delete_audiobook_with_files(ab.audiobook_id):
                                notify_success(f"Deleted '{ab.title}'.")
                                dlg.close()
                                render_library()
                            else:
                                notify_error("Failed to delete audiobook.")

                        ui.button("Delete", color="negative", on_click=do_delete).props("unelevated")
                dlg.open()

            for ctrl in (search_input, fmt_select, lang_select, voice_select, date_input, sort_select):
                ctrl.on_value_change(lambda _: render_library())

            render_library()
