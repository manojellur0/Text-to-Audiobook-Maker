"""Document upload and text extraction page for TXT, PDF, and DOCX files."""

from pathlib import Path
from nicegui import app, events, ui

import config
from database.db import DatabaseManager
from services.document_reader import DocumentReadError, DocumentReader, ExtractedDocument
from ui.layout import create_app_shell
from ui.styles import notify_error, notify_success, notify_warning
from utils.helpers import count_characters, count_words, estimate_reading_duration, format_duration
from utils.validators import ValidationError


async def _read_upload_event(e: events.UploadEventArguments) -> tuple[str, bytes]:
    """Extract filename and bytes cleanly across NiceGUI versions."""
    if hasattr(e, "file") and e.file is not None:
        name = getattr(e.file, "name", "document")
        data = await e.file.read()
        return name, data
    name = getattr(e, "name", "document")
    content = getattr(e, "content", None)
    data = content.read() if content is not None else b""
    return name, data


def register_upload_page(db: DatabaseManager) -> None:
    """Register the '/upload' route."""

    @ui.page("/upload")
    def upload_page() -> None:
        container = create_app_shell(db, "/upload", "Upload Document")
        reader = DocumentReader()
        state: dict = {"doc": None}

        with container:
            with ui.column().classes("gap-0"):
                ui.label("Upload & Extract Document").classes("text-2xl font-bold")
                ui.label(
                    f"Upload TXT, PDF, or DOCX files (max {config.MAX_UPLOAD_SIZE_MB} MB), review or edit extracted text, and convert to audio."
                ).classes("text-sm text-slate-500 dark:text-slate-400")

            with ui.row().classes("w-full gap-6 items-start flex-wrap lg:flex-nowrap"):
                # Upload & Document Info Column
                with ui.column().classes("w-full lg:w-96 gap-4"):
                    with ui.card().classes(
                        "w-full p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                        "border border-slate-200 dark:border-slate-700/70 gap-3"
                    ):
                        ui.label("Select or Drop Document").classes("text-base font-bold")

                        async def handle_upload(e: events.UploadEventArguments) -> None:
                            try:
                                filename, raw_bytes = await _read_upload_event(e)
                                doc = reader.read_bytes(filename, raw_bytes)
                                state["doc"] = doc
                                extracted_area.value = doc.text
                                render_doc_info(doc)
                                if doc.warning:
                                    notify_warning(doc.warning)
                                else:
                                    notify_success(f"Extracted {doc.word_count:,} words from '{doc.filename}'.")
                            except (ValidationError, DocumentReadError) as exc:
                                notify_error(str(exc))
                            except Exception as exc:
                                notify_error(f"Unexpected error reading document: {exc}")

                        ui.upload(
                            label="Drag & drop TXT, PDF, or DOCX here",
                            auto_upload=True,
                            max_file_size=config.MAX_UPLOAD_SIZE_BYTES,
                            on_upload=handle_upload,
                        ).props("accept='.txt,.pdf,.docx' color=primary flat bordered").classes("w-full")

                    info_card = ui.card().classes(
                        "w-full p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                        "border border-slate-200 dark:border-slate-700/70 gap-2"
                    )
                    with info_card:
                        ui.label("Document Details").classes("text-base font-bold")
                        info_content = ui.column().classes("w-full gap-1.5 text-sm text-slate-500")
                        with info_content:
                            ui.label("No document uploaded yet.")

                # Extracted Text Editor Column
                with ui.card().classes(
                    "flex-1 min-w-[300px] p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                    "border border-slate-200 dark:border-slate-700/70 gap-4"
                ):
                    with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                        ui.label("Extracted Text (Editable)").classes("text-base font-bold")
                        live_counts_lbl = ui.label("0 words · 0 chars · Est. 00:00").classes(
                            "text-xs text-slate-500 dark:text-slate-400"
                        )

                    extracted_area = (
                        ui.textarea(
                            placeholder="Extracted document text will appear here. You can edit it freely before converting to an audiobook..."
                        )
                        .props("outlined autogrow input-style='min-height: 340px; max-height: 500px;'")
                        .classes("w-full")
                    )

                    def update_counts() -> None:
                        txt = extracted_area.value or ""
                        w = count_words(txt)
                        c = count_characters(txt)
                        d = estimate_reading_duration(txt)
                        live_counts_lbl.text = f"{w:,} words · {c:,} chars · Est. {format_duration(d)}"

                    extracted_area.on_value_change(lambda _: update_counts())

                    with ui.row().classes("w-full items-center justify-end gap-2 flex-wrap"):
                        def download_txt() -> None:
                            txt = (extracted_area.value or "").strip()
                            if not txt:
                                notify_warning("No extracted text available to download.")
                                return
                            doc: ExtractedDocument | None = state["doc"]
                            stem = Path(doc.filename).stem if doc else "extracted_text"
                            ui.download(txt.encode("utf-8"), filename=f"{stem}_extracted.txt")

                        ui.button("Download Text", icon="download", on_click=download_txt).props(
                            "outline rounded color=grey"
                        )

                        def send_to_converter() -> None:
                            txt = (extracted_area.value or "").strip()
                            if not txt:
                                notify_error("Please upload a document or enter text first.")
                                return
                            doc: ExtractedDocument | None = state["doc"]
                            app.storage.user["converter_text"] = txt
                            app.storage.user["converter_title"] = Path(doc.filename).stem if doc else "Document Audiobook"
                            app.storage.user["converter_source_filename"] = doc.filename if doc else ""
                            app.storage.user["converter_source_type"] = doc.file_format if doc else "text"
                            ui.navigate.to("/convert")

                        ui.button(
                            "Convert to Audiobook",
                            icon="record_voice_over",
                            on_click=send_to_converter,
                        ).props("unelevated rounded color=primary")

        def render_doc_info(doc: ExtractedDocument) -> None:
            info_content.clear()
            with info_content:
                rows = [
                    ("Filename", doc.filename),
                    ("Format", doc.file_format.upper()),
                    ("Pages", str(doc.page_count) if doc.page_count is not None else "N/A"),
                    ("Words", f"{doc.word_count:,}"),
                    ("Characters", f"{doc.char_count:,}"),
                ]
                for k, v in rows:
                    with ui.row().classes("w-full justify-between text-xs py-1 border-b border-slate-100 dark:border-slate-700/60"):
                        ui.label(k).classes("text-slate-500")
                        ui.label(v).classes("font-semibold text-slate-800 dark:text-slate-100")
                if doc.warning:
                    with ui.card().classes("w-full p-2.5 mt-2 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-xl shadow-none"):
                        ui.label(doc.warning).classes("text-xs text-amber-700 dark:text-amber-300")
            update_counts()
