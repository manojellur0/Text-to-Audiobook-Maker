"""Text-to-Audio Converter page with real voice discovery, speech controls, and live progress."""

import asyncio
from pathlib import Path
from nicegui import app, ui

import config
from database.db import DatabaseManager
from services.audiobook_manager import (
    AudiobookManager,
    GenerationCancelledError,
    GenerationController,
    GenerationRequest,
)
from services.chapter_detector import ChapterDetector
from services.tts_engine import TTSError, VoiceInfo
from ui.layout import create_app_shell
from ui.styles import notify_error, notify_info, notify_success, notify_warning
from utils.helpers import (
    count_characters,
    count_words,
    estimate_reading_duration,
    format_duration,
)
from utils.validators import ValidationError


def register_converter_page(db: DatabaseManager, manager: AudiobookManager) -> None:
    """Register the '/convert' route."""

    @ui.page("/convert")
    async def converter_page() -> None:
        container = create_app_shell(db, "/convert", "Text-to-Audio Converter")
        chapter_detector = ChapterDetector()

        # Check if text/title was passed from Upload or History page
        prefill_text = app.storage.user.pop("converter_text", "")
        prefill_title = app.storage.user.pop("converter_title", "")
        prefill_source_file = app.storage.user.pop("converter_source_filename", "")
        prefill_source_type = app.storage.user.pop("converter_source_type", "text")

        default_engine = db.get_setting("default_engine", config.DEFAULT_ENGINE) or config.DEFAULT_ENGINE
        default_lang = db.get_setting("default_language", config.DEFAULT_LANGUAGE) or config.DEFAULT_LANGUAGE
        default_voice = db.get_setting("default_voice", config.DEFAULT_VOICE) or config.DEFAULT_VOICE
        default_speed = float(db.get_setting("default_speed", str(config.DEFAULT_SPEED)) or 1.0)
        default_fmt = db.get_setting("default_format", config.DEFAULT_FORMAT) or config.DEFAULT_FORMAT
        default_vol = int(db.get_setting("default_volume", str(config.DEFAULT_VOLUME)) or 100)

        state: dict = {
            "voices": [],  # list[VoiceInfo]
            "controller": None,  # GenerationController | None
            "generating": False,
            "source_filename": prefill_source_file,
            "source_type": prefill_source_type,
        }

        with container:
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                with ui.column().classes("gap-0"):
                    ui.label("Text-to-Audio Converter").classes("text-2xl font-bold")
                    ui.label("Write or paste text, customize voice settings, and generate your audiobook.").classes(
                        "text-sm text-slate-500 dark:text-slate-400"
                    )
                ui.button(
                    "Upload Document Instead",
                    icon="upload_file",
                    on_click=lambda: ui.navigate.to("/upload"),
                ).props("outline rounded color=primary size=sm")

            with ui.row().classes("w-full gap-6 items-start flex-wrap lg:flex-nowrap"):
                # Left Column: Text Editor & Generation Progress
                with ui.column().classes("flex-1 min-w-[300px] gap-4"):
                    with ui.card().classes(
                        "w-full p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                        "border border-slate-200 dark:border-slate-700/70 gap-4"
                    ):
                        title_input = ui.input(
                            label="Audiobook Title",
                            placeholder="e.g., Chapter 1 - The Adventure Begins",
                            value=prefill_title,
                        ).props("outlined dense").classes("w-full")

                        text_area = (
                            ui.textarea(
                                label="Audiobook Text",
                                placeholder="Type or paste your text here...\n\nTip: Use 'Chapter 1: Title' or '=== Chapter Title ===' on its own line to auto-split chapters.",
                                value=prefill_text,
                            )
                            .props("outlined autogrow input-style='min-height: 280px; max-height: 460px;'")
                            .classes("w-full")
                        )

                        # Live Counters & Editor Actions
                        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                            with ui.row().classes("items-center gap-4 text-xs text-slate-500 dark:text-slate-400"):
                                char_lbl = ui.label("0 chars")
                                word_lbl = ui.label("0 words")
                                est_lbl = ui.label("Est. 00:00")

                            with ui.row().classes("items-center gap-1.5"):
                                def insert_chapter_marker() -> None:
                                    current = text_area.value or ""
                                    sep = "\n\n" if current and not current.endswith("\n") else ""
                                    text_area.value = f"{current}{sep}=== New Chapter ===\n"
                                    update_stats()

                                ui.button("Add Chapter Marker", icon="bookmark_add", on_click=insert_chapter_marker).props(
                                    "flat dense no-caps size=sm color=primary"
                                )
                                ui.button("Preview Text", icon="visibility", on_click=lambda: open_text_preview()).props(
                                    "flat dense no-caps size=sm"
                                )
                                ui.button("Clear", icon="clear", on_click=lambda: clear_editor()).props(
                                    "flat dense no-caps size=sm color=negative"
                                )

                    # Progress & Active Controls Card
                    progress_card = ui.card().classes(
                        "w-full p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                        "border border-slate-200 dark:border-slate-700/70 gap-3"
                    )
                    with progress_card:
                        with ui.row().classes("w-full items-center justify-between"):
                            status_lbl = ui.label("Ready to generate").classes("text-sm font-semibold")
                            pct_lbl = ui.label("0%").classes("text-xs font-mono text-slate-500")
                        progress_bar = ui.linear_progress(value=0, show_value=False).props("rounded size=10px color=primary")

                        with ui.row().classes("w-full items-center gap-2 flex-wrap pt-1"):
                            generate_btn = ui.button(
                                "Generate Audiobook",
                                icon="auto_awesome",
                                on_click=lambda: asyncio.create_task(start_generation()),
                            ).props("unelevated rounded color=primary")

                            preview_btn = ui.button(
                                "Preview Voice",
                                icon="hearing",
                                on_click=lambda: asyncio.create_task(preview_voice()),
                            ).props("outline rounded color=secondary")

                            pause_btn = ui.button("Pause", icon="pause", on_click=lambda: pause_job()).props(
                                "flat rounded color=warning"
                            )
                            pause_btn.set_visibility(False)

                            resume_btn = ui.button("Resume", icon="play_arrow", on_click=lambda: resume_job()).props(
                                "flat rounded color=positive"
                            )
                            resume_btn.set_visibility(False)

                            stop_btn = ui.button("Stop", icon="stop", on_click=lambda: stop_job()).props(
                                "flat rounded color=negative"
                            )
                            stop_btn.set_visibility(False)

                            ui.button("Reset", icon="restart_alt", on_click=lambda: reset_all()).props(
                                "flat rounded color=grey"
                            )

                        preview_audio_container = ui.row().classes("w-full items-center gap-2 pt-2")
                        result_banner = ui.row().classes("w-full items-center justify-between gap-2 pt-2")

                # Right Column: Voice & Speech Settings
                with ui.card().classes(
                    "w-full lg:w-96 p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                    "border border-slate-200 dark:border-slate-700/70 gap-4"
                ):
                    ui.label("Voice & Speech Settings").classes("text-base font-bold")

                    engine_options = {e.engine_id: e.display_name for e in manager.registry.list_engines()}
                    engine_select = ui.select(
                        options=engine_options,
                        value=default_engine if default_engine in engine_options else "edge-tts",
                        label="TTS Engine",
                    ).props("outlined dense").classes("w-full")

                    with ui.row().classes("w-full gap-2"):
                        lang_select = ui.select(
                            options={"all": "All Languages"},
                            value="all",
                            label="Language / Accent",
                        ).props("outlined dense").classes("flex-1")

                        gender_select = ui.select(
                            options={"all": "All", "Female": "Female", "Male": "Male"},
                            value="all",
                            label="Gender",
                        ).props("outlined dense").classes("w-28")

                    voice_select = ui.select(
                        options={},
                        label="Voice",
                    ).props("outlined dense use-input").classes("w-full")

                    voice_style_lbl = ui.label("").classes("text-xs text-slate-500 dark:text-slate-400")

                    # Speed, Pitch, Volume
                    with ui.column().classes("w-full gap-1"):
                        with ui.row().classes("w-full justify-between text-xs font-medium"):
                            ui.label("Speaking Speed")
                            speed_val_lbl = ui.label(f"{default_speed:.2f}x")
                        speed_slider = ui.slider(min=0.5, max=2.0, step=0.05, value=default_speed).classes("w-full")

                    with ui.column().classes("w-full gap-1"):
                        with ui.row().classes("w-full justify-between text-xs font-medium"):
                            ui.label("Voice Pitch (Hz)")
                            pitch_val_lbl = ui.label("0 Hz")
                        pitch_slider = ui.slider(min=-20, max=20, step=2, value=0).classes("w-full")

                    with ui.column().classes("w-full gap-1"):
                        with ui.row().classes("w-full justify-between text-xs font-medium"):
                            ui.label("Volume")
                            vol_val_lbl = ui.label(f"{default_vol}%")
                        vol_slider = ui.slider(min=10, max=100, step=5, value=default_vol).classes("w-full")

                    format_select = ui.select(
                        options={"mp3": "MP3 (Compressed)", "wav": "WAV (Uncompressed)"},
                        value=default_fmt,
                        label="Output Format",
                    ).props("outlined dense").classes("w-full")

                    split_chapters_cb = ui.checkbox("Auto-detect & generate chapters", value=True)

                    with ui.expansion("Advanced Pauses", icon="tune").classes("w-full text-xs"):
                        para_pause_input = ui.number(
                            label="Paragraph Pause (ms)", value=config.DEFAULT_PARAGRAPH_PAUSE_MS, min=0, max=3000, step=50
                        ).props("outlined dense").classes("w-full mb-2")
                        chap_pause_input = ui.number(
                            label="Chapter Pause (ms)", value=config.DEFAULT_CHAPTER_PAUSE_MS, min=0, max=5000, step=100
                        ).props("outlined dense").classes("w-full")

        # --- Helper & Event Functions ---
        def update_stats() -> None:
            txt = text_area.value or ""
            chars = count_characters(txt)
            words = count_words(txt)
            est = estimate_reading_duration(txt, speed=float(speed_slider.value))
            char_lbl.text = f"{chars:,} chars"
            word_lbl.text = f"{words:,} words"
            est_lbl.text = f"Est. {format_duration(est)}"

        text_area.on_value_change(lambda _: update_stats())
        speed_slider.on_value_change(lambda e: (setattr(speed_val_lbl, "text", f"{float(e.value):.2f}x"), update_stats()))
        pitch_slider.on_value_change(lambda e: setattr(pitch_val_lbl, "text", f"{int(e.value):+d} Hz"))
        vol_slider.on_value_change(lambda e: setattr(vol_val_lbl, "text", f"{int(e.value)}%"))

        def update_voice_styles() -> None:
            vid = voice_select.value
            match = next((v for v in state["voices"] if v.id == vid), None)
            if match and match.styles:
                voice_style_lbl.text = f"Available styles: {', '.join(match.styles[:6])}"
            elif match:
                voice_style_lbl.text = f"Language: {match.language} · Gender: {match.gender}"
            else:
                voice_style_lbl.text = ""

        def apply_voice_filters() -> None:
            voices: list[VoiceInfo] = state["voices"]
            lang = lang_select.value
            gender = gender_select.value
            filtered = [
                v
                for v in voices
                if (lang == "all" or v.language == lang)
                and (gender == "all" or v.gender.lower() == gender.lower())
            ]
            opts = {v.id: v.label for v in filtered}
            voice_select.options = opts
            if default_voice in opts:
                voice_select.value = default_voice
            elif opts:
                voice_select.value = next(iter(opts))
            else:
                voice_select.value = None
            voice_select.update()
            update_voice_styles()

        async def load_voices_for_engine() -> None:
            eng_id = engine_select.value
            engine = manager.registry.get(eng_id)
            pitch_slider.set_enabled(engine.supports_pitch)
            if not engine.supports_pitch:
                pitch_slider.value = 0

            voice_select.options = {}
            voice_select.value = None
            voice_style_lbl.text = "Loading voices..."
            try:
                voices = await engine.list_voices()
                state["voices"] = voices
                langs = sorted({v.language for v in voices if v.language})
                lang_opts = {"all": "All Languages"} | {l: l for l in langs}
                lang_select.options = lang_opts
                if default_lang in lang_opts and eng_id == "edge-tts":
                    lang_select.value = default_lang
                else:
                    lang_select.value = "all"
                lang_select.update()
                apply_voice_filters()
            except TTSError as exc:
                state["voices"] = []
                voice_style_lbl.text = str(exc)
                notify_warning(str(exc))

        engine_select.on_value_change(lambda _: asyncio.create_task(load_voices_for_engine()))
        lang_select.on_value_change(lambda _: apply_voice_filters())
        gender_select.on_value_change(lambda _: apply_voice_filters())
        voice_select.on_value_change(lambda _: update_voice_styles())

        def clear_editor() -> None:
            text_area.value = ""
            title_input.value = ""
            state["source_filename"] = ""
            state["source_type"] = "text"
            update_stats()

        def open_text_preview() -> None:
            txt = (text_area.value or "").strip()
            if not txt:
                notify_warning("Nothing to preview yet.")
                return
            chapters = chapter_detector.detect_chapters(txt, default_title=title_input.value or "Full Text")
            with ui.dialog() as dlg, ui.card().classes("w-full max-w-2xl p-6 rounded-2xl gap-3"):
                ui.label("Text & Chapter Preview").classes("text-lg font-bold")
                ui.label(f"Detected {len(chapters)} chapter(s)").classes("text-xs text-indigo-500 font-semibold")
                with ui.column().classes("w-full max-h-80 overflow-y-auto gap-2 soft-scroll"):
                    for ch in chapters:
                        with ui.card().classes("w-full p-3 bg-slate-50 dark:bg-slate-900 rounded-xl shadow-none"):
                            ui.label(f"Chapter {ch.chapter_number}: {ch.title}").classes("font-semibold text-sm")
                            ui.label(ch.text[:240] + ("..." if len(ch.text) > 240 else "")).classes(
                                "text-xs text-slate-600 dark:text-slate-300 whitespace-pre-wrap"
                            )
                ui.button("Close", on_click=dlg.close).props("flat color=primary").classes("self-end")
            dlg.open()

        async def preview_voice() -> None:
            if not voice_select.value:
                notify_error("Please select a voice first.")
                return
            sample = (text_area.value or "").strip()[:220] or (
                "Hello! This is a sample preview of your selected audiobook voice."
            )
            preview_btn.disable()
            try:
                out_path = await manager.generate_preview(
                    sample_text=sample,
                    engine_id=engine_select.value,
                    voice=voice_select.value,
                    speed=float(speed_slider.value),
                    pitch=int(pitch_slider.value),
                    volume=int(vol_slider.value),
                )
                rel = out_path.relative_to(config.TEMP_DIR)
                url = f"/media/temp/{rel.as_posix()}"
                preview_audio_container.clear()
                with preview_audio_container:
                    ui.label("Voice Preview:").classes("text-xs font-semibold text-slate-500")
                    ui.audio(url).props("autoplay controls").classes("w-full")
                notify_success("Playing voice preview.")
            except Exception as exc:
                notify_error(f"Preview failed: {exc}")
            finally:
                preview_btn.enable()

        def set_generating_ui(active: bool) -> None:
            state["generating"] = active
            generate_btn.set_enabled(not active)
            pause_btn.set_visibility(active)
            stop_btn.set_visibility(active)
            resume_btn.set_visibility(False)

        def pause_job() -> None:
            ctrl: GenerationController | None = state["controller"]
            if ctrl:
                ctrl.pause()
                pause_btn.set_visibility(False)
                resume_btn.set_visibility(True)
                status_lbl.text = "Paused"
                notify_info("Generation paused.")

        def resume_job() -> None:
            ctrl: GenerationController | None = state["controller"]
            if ctrl:
                ctrl.resume()
                resume_btn.set_visibility(False)
                pause_btn.set_visibility(True)
                status_lbl.text = "Resuming..."
                notify_info("Generation resumed.")

        def stop_job() -> None:
            ctrl: GenerationController | None = state["controller"]
            if ctrl:
                ctrl.cancel()
                status_lbl.text = "Stopping..."

        def reset_all() -> None:
            if state["generating"]:
                stop_job()
            clear_editor()
            speed_slider.value = default_speed
            pitch_slider.value = 0
            vol_slider.value = default_vol
            format_select.value = default_fmt
            progress_bar.value = 0
            pct_lbl.text = "0%"
            status_lbl.text = "Ready to generate"
            result_banner.clear()
            preview_audio_container.clear()

        async def start_generation() -> None:
            if state["generating"]:
                notify_warning("An audiobook is already being generated.")
                return
            if not voice_select.value:
                notify_error("Please select a voice before generating.")
                return

            result_banner.clear()
            ctrl = GenerationController()
            state["controller"] = ctrl
            set_generating_ui(True)

            selected_voice = next((v for v in state["voices"] if v.id == voice_select.value), None)
            lang_val = selected_voice.language if selected_voice else (lang_select.value or config.DEFAULT_LANGUAGE)

            req = GenerationRequest(
                title=title_input.value or (
                    Path(state["source_filename"]).stem if state["source_filename"] else "Untitled Audiobook"
                ),
                text=text_area.value or "",
                source_filename=state["source_filename"],
                source_type=state["source_type"],
                engine_id=engine_select.value,
                voice=voice_select.value,
                language=lang_val,
                speed=float(speed_slider.value),
                pitch=int(pitch_slider.value),
                volume=int(vol_slider.value),
                output_format=format_select.value,
                split_chapters=bool(split_chapters_cb.value),
                paragraph_pause_ms=int(para_pause_input.value or 0),
                chapter_pause_ms=int(chap_pause_input.value or 0),
            )

            def on_progress(pct: float, msg: str) -> None:
                progress_bar.value = pct
                pct_lbl.text = f"{int(round(pct * 100))}%"
                status_lbl.text = msg

            try:
                audiobook = await manager.generate_audiobook(req, controller=ctrl, on_progress=on_progress)
                notify_success(f"Audiobook '{audiobook.title}' generated successfully!")
                with result_banner:
                    ui.label(f"Saved: {audiobook.audio_filename}").classes(
                        "text-sm font-semibold text-emerald-600 dark:text-emerald-400"
                    )
                    with ui.row().classes("gap-2"):
                        ui.button(
                            "Listen Now",
                            icon="play_arrow",
                            on_click=lambda aid=audiobook.audiobook_id: ui.navigate.to(f"/player/{aid}"),
                        ).props("unelevated rounded color=positive size=sm")
                        ui.button(
                            "Download",
                            icon="download",
                            on_click=lambda p=audiobook.audio_path, fn=audiobook.audio_filename: ui.download(p, filename=fn),
                        ).props("outline rounded color=primary size=sm")
            except GenerationCancelledError:
                status_lbl.text = "Generation stopped."
                progress_bar.value = 0
                pct_lbl.text = "0%"
                notify_info("Audiobook generation was stopped.")
            except (ValidationError, TTSError, Exception) as exc:
                status_lbl.text = "Generation failed."
                notify_error(str(exc))
            finally:
                state["controller"] = None
                set_generating_ui(False)

        update_stats()
        await load_voices_for_engine()
