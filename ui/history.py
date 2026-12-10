"""Generation History page with search, reopen, regenerate, delete, and CSV export."""

import csv
import io
from nicegui import app, ui

from database.db import DatabaseManager
from database.models import GenerationHistoryEntry
from ui.layout import create_app_shell
from ui.styles import notify_error, notify_info, notify_success, notify_warning
from utils.helpers import format_timestamp


def register_history_page(db: DatabaseManager) -> None:
    """Register the '/history' route."""

    @ui.page("/history")
    def history_page() -> None:
        container = create_app_shell(db, "/history", "Generation History")

        with container:
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                with ui.column().classes("gap-0"):
                    ui.label("Generation History").classes("text-2xl font-bold")
                    ui.label("Track every conversion, reopen audiobooks, regenerate with new settings, or export CSV.").classes(
                        "text-sm text-slate-500 dark:text-slate-400"
                    )

                with ui.row().classes("gap-2"):
                    def export_csv() -> None:
                        entries = db.list_history(
                            search=search_input.value or "",
                            status=status_select.value or "all",
                        )
                        if not entries:
                            notify_warning("No history entries to export.")
                            return
                        buf = io.StringIO()
                        writer = csv.writer(buf)
                        writer.writerow(
                            [
                                "History ID",
                                "Audiobook ID",
                                "Title",
                                "Source Type",
                                "Voice",
                                "Language",
                                "Format",
                                "Status",
                                "Date",
                                "Audio Path",
                                "Error Message",
                            ]
                        )
                        for e in entries:
                            writer.writerow(
                                [
                                    e.history_id,
                                    e.audiobook_id or "",
                                    e.title,
                                    e.source_type,
                                    e.voice,
                                    e.language,
                                    e.format,
                                    e.generation_status,
                                    e.generation_date,
                                    e.audio_path,
                                    e.error_message,
                                ]
                            )
                        ui.download(buf.getvalue().encode("utf-8"), filename="audiobook_generation_history.csv")

                    ui.button("Export CSV", icon="download", on_click=export_csv).props(
                        "outline rounded color=primary size=sm"
                    )

                    def confirm_clear_all() -> None:
                        with ui.dialog() as dlg, ui.card().classes("p-5 rounded-2xl gap-3"):
                            ui.label("Clear All History?").classes("text-lg font-bold")
                            ui.label("This removes all generation history records (your saved audio files remain in the library).").classes(
                                "text-sm text-slate-600 dark:text-slate-300"
                            )
                            with ui.row().classes("w-full justify-end gap-2"):
                                ui.button("Cancel", on_click=dlg.close).props("flat")

                                def do_clear() -> None:
                                    count = db.clear_history()
                                    notify_info(f"Cleared {count} history record(s).")
                                    dlg.close()
                                    render_history()

                                ui.button("Clear All", color="negative", on_click=do_clear).props("unelevated")
                        dlg.open()

                    ui.button("Clear History", icon="delete_sweep", on_click=confirm_clear_all).props(
                        "flat rounded color=negative size=sm"
                    )

            # Search & Status Filter
            with ui.card().classes(
                "w-full p-4 rounded-2xl bg-white dark:bg-slate-800/80 "
                "border border-slate-200 dark:border-slate-700/70"
            ):
                with ui.row().classes("w-full items-center gap-3 flex-wrap"):
                    search_input = ui.input(
                        placeholder="Search history by title, voice, language, or text snippet..."
                    ).props("outlined dense clearable").classes("flex-1 min-w-[220px]")
                    with search_input.add_slot("prepend"):
                        ui.icon("search")

                    status_select = ui.select(
                        options={
                            "all": "All Statuses",
                            "completed": "Completed",
                            "failed": "Failed",
                            "cancelled": "Stopped",
                        },
                        value="all",
                        label="Status",
                    ).props("outlined dense").classes("w-40")

            list_col = ui.column().classes("w-full gap-3")

            def render_history() -> None:
                entries = db.list_history(
                    search=search_input.value or "",
                    status=status_select.value or "all",
                )
                list_col.clear()
                with list_col:
                    if not entries:
                        with ui.card().classes(
                            "w-full p-8 items-center text-center bg-white dark:bg-slate-800/60 "
                            "border border-dashed border-slate-300 dark:border-slate-700 rounded-2xl"
                        ):
                            ui.icon("history", size="42px").classes("text-slate-400 mb-2")
                            ui.label("No generation history entries found").classes("font-semibold")
                        return

                    for entry in entries:
                        _render_entry(entry)

            def _render_entry(entry: GenerationHistoryEntry) -> None:
                status_colors = {
                    "completed": "positive",
                    "failed": "negative",
                    "cancelled": "warning",
                }
                badge_color = status_colors.get(entry.generation_status, "grey")

                with ui.card().classes(
                    "app-card w-full p-4 bg-white dark:bg-slate-800/80 "
                    "border border-slate-200 dark:border-slate-700/70"
                ):
                    with ui.row().classes("w-full items-start justify-between flex-wrap gap-3"):
                        with ui.column().classes("gap-1 flex-1 min-w-[240px]"):
                            with ui.row().classes("items-center gap-2 flex-wrap"):
                                ui.label(entry.title or "Untitled Conversion").classes("font-bold text-base")
                                ui.badge(entry.generation_status.upper(), color=badge_color)
                                if entry.format:
                                    ui.badge(entry.format.upper(), color="indigo").props("outline")
                                ui.badge(entry.source_type.upper(), color="grey").props("outline")

                            ui.label(
                                f"{format_timestamp(entry.generation_date)} · Voice: {entry.voice or 'N/A'} · "
                                f"Language: {entry.language or 'N/A'}"
                            ).classes("text-xs text-slate-500 dark:text-slate-400")

                            if entry.source_preview:
                                ui.label(f'"{entry.source_preview}"').classes(
                                    "text-xs text-slate-600 dark:text-slate-300 italic line-clamp-2 mt-1"
                                )
                            if entry.error_message:
                                ui.label(f"Note: {entry.error_message}").classes("text-xs text-red-500 mt-1")

                        with ui.row().classes("items-center gap-1"):
                            if entry.audiobook_id:
                                ui.button(
                                    "Reopen",
                                    icon="play_circle",
                                    on_click=lambda aid=entry.audiobook_id: ui.navigate.to(f"/player/{aid}"),
                                ).props("flat rounded color=primary size=sm")

                            def regenerate(item=entry) -> None:
                                text_to_use = item.source_preview
                                src_file = ""
                                if item.audiobook_id:
                                    ab = db.get_audiobook(item.audiobook_id)
                                    if ab and ab.source_text:
                                        text_to_use = ab.source_text
                                        src_file = ab.source_filename
                                app.storage.user["converter_text"] = text_to_use
                                app.storage.user["converter_title"] = item.title
                                app.storage.user["converter_source_filename"] = src_file
                                app.storage.user["converter_source_type"] = item.source_type
                                ui.navigate.to("/convert")

                            ui.button(
                                "Regenerate",
                                icon="refresh",
                                on_click=regenerate,
                            ).props("flat rounded color=secondary size=sm")

                            def delete_one(hid=entry.history_id) -> None:
                                if db.delete_history_entry(hid):
                                    notify_success("History entry removed.")
                                    render_history()
                                else:
                                    notify_error("Failed to remove history entry.")

                            ui.button(icon="delete_outline", on_click=delete_one).props(
                                "flat round color=negative size=sm"
                            ).tooltip("Delete Entry")

            search_input.on_value_change(lambda _: render_history())
            status_select.on_value_change(lambda _: render_history())
            render_history()
