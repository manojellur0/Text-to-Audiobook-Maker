"""Browser-based Audiobook Player with chapter navigation, speed, volume, and seek controls."""

from pathlib import Path
from nicegui import ui

import config
from database.db import DatabaseManager
from database.models import Audiobook
from ui.layout import create_app_shell
from ui.styles import notify_error, notify_info
from utils.helpers import format_duration, format_file_size, format_timestamp


def _to_media_url(file_path: str) -> str:
    """Convert an absolute storage path into a static URL served by NiceGUI."""
    p = Path(file_path).resolve()
    try:
        rel = p.relative_to(config.AUDIOBOOKS_DIR.resolve())
        return f"/media/audiobooks/{rel.as_posix()}"
    except ValueError:
        pass
    try:
        rel = p.relative_to(config.CHAPTERS_DIR.resolve())
        return f"/media/chapters/{rel.as_posix()}"
    except ValueError:
        return ""


def register_player_page(db: DatabaseManager) -> None:
    """Register '/player' and '/player/{audiobook_id}' routes."""

    @ui.page("/player")
    def player_index_page() -> None:
        all_books = db.list_audiobooks(sort_by="newest")
        if all_books:
            _render_player(db, all_books[0].audiobook_id)
        else:
            _render_player(db, None)

    @ui.page("/player/{audiobook_id}")
    def player_detail_page(audiobook_id: str) -> None:
        _render_player(db, audiobook_id)


def _render_player(db: DatabaseManager, audiobook_id: str | None) -> None:
    container = create_app_shell(db, "/player", "Audio Player")
    all_books = db.list_audiobooks(sort_by="newest")
    audiobook: Audiobook | None = db.get_audiobook(audiobook_id) if audiobook_id else None

    with container:
        if not all_books:
            with ui.card().classes(
                "w-full p-10 items-center text-center bg-white dark:bg-slate-800/80 "
                "border border-slate-200 dark:border-slate-700 rounded-2xl"
            ):
                ui.icon("headphones_off", size="48px").classes("text-slate-400 mb-2")
                ui.label("No Audiobooks Available").classes("text-xl font-bold")
                ui.label("Generate your first audiobook to start listening here.").classes(
                    "text-sm text-slate-500 dark:text-slate-400 mb-4"
                )
                ui.button(
                    "Go to Converter",
                    icon="record_voice_over",
                    on_click=lambda: ui.navigate.to("/convert"),
                ).props("unelevated rounded color=primary")
            return

        if audiobook is None:
            notify_error("Requested audiobook was not found.")
            audiobook = all_books[0]

        # Audiobook selector bar
        book_options = {b.audiobook_id: f"{b.title} ({b.format.upper()})" for b in all_books}
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
            ui.label("Audiobook Player").classes("text-xl font-bold text-slate-800 dark:text-slate-100")
            ui.select(
                options=book_options,
                value=audiobook.audiobook_id,
                label="Switch Audiobook",
                on_change=lambda e: ui.navigate.to(f"/player/{e.value}"),
            ).props("outlined dense").classes("w-72")

        chapters = audiobook.chapters or []
        state = {
            "chapter_idx": -1,  # -1 means full audiobook
            "speed": 1.0,
            "volume": int(db.get_setting("default_volume", "100") or 100),
            "is_playing": False,
            "seeking": False,
        }

        main_url = _to_media_url(audiobook.audio_path)
        audio_el_id = f"ab_audio_{audiobook.audiobook_id[:8]}"

        # Hidden native HTML5 audio element for browser playback
        ui.html(
            f'<audio id="{audio_el_id}" preload="metadata" src="{main_url}" style="display:none;"></audio>',
            sanitize=False,
        )

        with ui.row().classes("w-full gap-6 items-start flex-wrap lg:flex-nowrap"):
            # Player Card
            with ui.card().classes(
                "flex-1 min-w-[300px] p-6 rounded-2xl bg-white dark:bg-slate-800/80 "
                "border border-slate-200 dark:border-slate-700/70 gap-5"
            ):
                with ui.row().classes("w-full items-center gap-4"):
                    with ui.element("div").classes(
                        "w-16 h-16 rounded-2xl gradient-hero text-white flex items-center justify-center shrink-0 shadow-md"
                    ):
                        ui.icon("graphic_eq", size="32px")
                    with ui.column().classes("gap-0.5 min-w-0 flex-1"):
                        ui.label(audiobook.title).classes("text-xl font-bold truncate")
                        now_playing_label = ui.label("Playing: Full Audiobook").classes(
                            "text-sm text-indigo-600 dark:text-indigo-400 font-medium"
                        )
                        ui.label(
                            f"{audiobook.voice} · {audiobook.language} · {audiobook.format.upper()} · "
                            f"{format_file_size(audiobook.file_size)} · {format_timestamp(audiobook.created_at)}"
                        ).classes("text-xs text-slate-500 dark:text-slate-400")

                # Progress Bar & Timestamps
                with ui.column().classes("w-full gap-1"):
                    progress_slider = ui.slider(min=0, max=max(1.0, audiobook.duration or 1.0), step=0.5, value=0).classes(
                        "w-full"
                    )
                    with ui.row().classes("w-full justify-between text-xs font-mono text-slate-500"):
                        current_time_lbl = ui.label("00:00")
                        total_time_lbl = ui.label(format_duration(audiobook.duration))

                # Primary Transport Controls
                with ui.row().classes("w-full items-center justify-center gap-2 sm:gap-3 flex-wrap"):
                    ui.button(
                        icon="skip_previous",
                        on_click=lambda: switch_chapter(state["chapter_idx"] - 1),
                    ).props("flat round size=md").tooltip("Previous Chapter")

                    ui.button(
                        "-15s",
                        icon="replay_10",
                        on_click=lambda: ui.run_javascript(
                            f"const a=document.getElementById('{audio_el_id}'); if(a){{a.currentTime=Math.max(0,a.currentTime-15);}}"
                        ),
                    ).props("flat rounded size=sm").tooltip("Seek Backward 15s")

                    play_btn = ui.button(
                        "Play",
                        icon="play_arrow",
                        on_click=lambda: toggle_play(),
                    ).props("unelevated rounded color=primary size=lg").classes("px-6")

                    stop_btn = ui.button(
                        icon="stop",
                        on_click=lambda: stop_audio(),
                    ).props("flat round color=negative size=md").tooltip("Stop")

                    ui.button(
                        "+15s",
                        icon="forward_10",
                        on_click=lambda: ui.run_javascript(
                            f"const a=document.getElementById('{audio_el_id}'); if(a){{a.currentTime=Math.min(a.duration||99999,a.currentTime+15);}}"
                        ),
                    ).props("flat rounded size=sm").tooltip("Seek Forward 15s")

                    ui.button(
                        icon="skip_next",
                        on_click=lambda: switch_chapter(state["chapter_idx"] + 1),
                    ).props("flat round size=md").tooltip("Next Chapter")

                # Speed & Volume Controls
                with ui.row().classes(
                    "w-full items-center justify-between flex-wrap gap-4 pt-3 "
                    "border-t border-slate-200 dark:border-slate-700"
                ):
                    with ui.row().classes("items-center gap-1.5 flex-wrap"):
                        ui.label("Speed:").classes("text-xs font-semibold text-slate-500 mr-1")
                        speed_buttons: dict[float, ui.button] = {}

                        def set_speed(spd: float) -> None:
                            state["speed"] = spd
                            ui.run_javascript(
                                f"const a=document.getElementById('{audio_el_id}'); if(a) a.playbackRate={spd};"
                            )
                            for s_val, btn in speed_buttons.items():
                                btn.props(f"unelevated={s_val == spd} flat={s_val != spd} color={'primary' if s_val == spd else 'grey'}")

                        for spd in config.SUPPORTED_SPEEDS:
                            b = ui.button(
                                f"{spd}x",
                                on_click=lambda s=spd: set_speed(s),
                            ).props(
                                f"{'unelevated' if spd == 1.0 else 'flat'} rounded size=xs "
                                f"color={'primary' if spd == 1.0 else 'grey'}"
                            )
                            speed_buttons[spd] = b

                    with ui.row().classes("items-center gap-2 min-w-[180px]"):
                        ui.icon("volume_up", size="20px").classes("text-slate-500")

                        def on_vol_change(e) -> None:
                            vol = float(e.value) / 100.0
                            ui.run_javascript(
                                f"const a=document.getElementById('{audio_el_id}'); if(a) a.volume={vol};"
                            )

                        ui.slider(min=0, max=100, value=state["volume"], on_change=on_vol_change).classes("w-32")

                # Download Actions
                with ui.row().classes("w-full justify-end gap-2"):
                    def download_full() -> None:
                        p = Path(audiobook.audio_path)
                        if not p.exists():
                            notify_error("Audio file not found on disk.")
                            return
                        ui.download(str(p), filename=audiobook.audio_filename)

                    ui.button("Download Audiobook", icon="download", on_click=download_full).props(
                        "outline rounded color=primary size=sm"
                    )

            # Chapter Navigation Panel
            with ui.card().classes(
                "w-full lg:w-80 p-5 rounded-2xl bg-white dark:bg-slate-800/80 "
                "border border-slate-200 dark:border-slate-700/70 gap-3"
            ):
                ui.label("Chapters").classes("text-base font-bold")
                chapter_list_col = ui.column().classes("w-full gap-2 max-h-96 overflow-y-auto soft-scroll")

                def render_chapters_list() -> None:
                    chapter_list_col.clear()
                    with chapter_list_col:
                        is_full = state["chapter_idx"] == -1
                        ui.button(
                            f"Full Audiobook ({format_duration(audiobook.duration)})",
                            icon="album",
                            on_click=lambda: switch_chapter(-1),
                        ).props(
                            f"{'unelevated' if is_full else 'flat'} no-caps align=left "
                            f"color={'primary' if is_full else 'grey'}"
                        ).classes("w-full justify-start rounded-xl")

                        if not chapters:
                            ui.label("Single-track audiobook (no split chapters).").classes(
                                "text-xs text-slate-400 px-2 pt-1"
                            )
                        else:
                            for idx, ch in enumerate(chapters):
                                active = state["chapter_idx"] == idx
                                ui.button(
                                    f"{ch.chapter_number}. {ch.chapter_title} ({format_duration(ch.duration)})",
                                    icon="play_circle_outline" if not active else "graphic_eq",
                                    on_click=lambda i=idx: switch_chapter(i),
                                ).props(
                                    f"{'unelevated' if active else 'flat'} no-caps align=left "
                                    f"color={'primary' if active else 'grey'}"
                                ).classes("w-full justify-start rounded-xl text-left")

        async def toggle_play() -> None:
            is_paused = await ui.run_javascript(
                f"(() => {{ const a=document.getElementById('{audio_el_id}'); return !a || a.paused; }})()"
            )
            if is_paused:
                await ui.run_javascript(
                    f"const a=document.getElementById('{audio_el_id}'); if(a){{ a.playbackRate={state['speed']}; a.play(); }}"
                )
                state["is_playing"] = True
                play_btn.props("icon=pause")
                play_btn.text = "Pause"
            else:
                await ui.run_javascript(
                    f"const a=document.getElementById('{audio_el_id}'); if(a) a.pause();"
                )
                state["is_playing"] = False
                play_btn.props("icon=play_arrow")
                play_btn.text = "Resume"

        def stop_audio() -> None:
            ui.run_javascript(
                f"const a=document.getElementById('{audio_el_id}'); if(a){{ a.pause(); a.currentTime=0; }}"
            )
            state["is_playing"] = False
            play_btn.props("icon=play_arrow")
            play_btn.text = "Play"
            progress_slider.value = 0
            current_time_lbl.text = "00:00"

        def switch_chapter(new_idx: int) -> None:
            if new_idx < -1 or new_idx >= len(chapters):
                notify_info("Reached the boundary of available chapters.")
                return
            state["chapter_idx"] = new_idx
            if new_idx == -1:
                url = main_url
                now_playing_label.text = "Playing: Full Audiobook"
                dur = audiobook.duration or 1.0
            else:
                ch = chapters[new_idx]
                url = _to_media_url(ch.audio_path)
                now_playing_label.text = f"Playing: Chapter {ch.chapter_number} — {ch.chapter_title}"
                dur = ch.duration or 1.0

            progress_slider._props["max"] = max(1.0, dur)
            progress_slider.value = 0
            total_time_lbl.text = format_duration(dur)
            ui.run_javascript(
                f"const a=document.getElementById('{audio_el_id}'); "
                f"if(a){{ a.src='{url}'; a.playbackRate={state['speed']}; a.play(); }}"
            )
            state["is_playing"] = True
            play_btn.props("icon=pause")
            play_btn.text = "Pause"
            render_chapters_list()

        def on_slider_change(e) -> None:
            # Only seek when user drags/clicks slider
            if state["seeking"]:
                return
            target = float(e.value)
            ui.run_javascript(
                f"const a=document.getElementById('{audio_el_id}'); "
                f"if(a && Math.abs(a.currentTime - {target}) > 1.2){{ a.currentTime={target}; }}"
            )

        progress_slider.on_value_change(on_slider_change)

        async def sync_playback_ui() -> None:
            try:
                info = await ui.run_javascript(
                    f"(() => {{ const a=document.getElementById('{audio_el_id}'); "
                    f"if(!a) return null; "
                    f"return {{ t: a.currentTime || 0, d: isFinite(a.duration) ? a.duration : 0, paused: a.paused, ended: a.ended }}; }})()"
                )
            except Exception:
                return
            if not info:
                return
            state["seeking"] = True
            if info["d"] > 0:
                progress_slider._props["max"] = info["d"]
                total_time_lbl.text = format_duration(info["d"])
            progress_slider.value = info["t"]
            current_time_lbl.text = format_duration(info["t"])
            state["seeking"] = False
            if info["ended"]:
                state["is_playing"] = False
                play_btn.props("icon=play_arrow")
                play_btn.text = "Play"

        ui.timer(0.5, sync_playback_ui)
        render_chapters_list()
