"""Modular Text-to-Speech engine architecture with Edge TTS and offline pyttsx3."""

from abc import ABC, abstractmethod
import asyncio
from dataclasses import dataclass, field
from pathlib import Path

from utils.logger import get_logger

logger = get_logger("tts_engine")


class TTSError(Exception):
    """Raised when a TTS engine fails to list voices or synthesize speech."""


@dataclass
class VoiceInfo:
    """Metadata describing an available TTS voice."""

    id: str
    name: str
    language: str
    gender: str = "Neutral"
    styles: list[str] = field(default_factory=list)
    engine: str = "edge-tts"

    @property
    def label(self) -> str:
        """Human-friendly label for dropdowns."""
        return f"{self.name} ({self.gender}) · {self.language}"


class TTSEngine(ABC):
    """Abstract base class for pluggable TTS engines."""

    engine_id: str = ""
    display_name: str = ""
    native_format: str = "mp3"
    supports_pitch: bool = False
    supports_volume: bool = True

    @abstractmethod
    async def list_voices(self, force_refresh: bool = False) -> list[VoiceInfo]:
        """Return actual voices supported by this engine."""

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        output_path: Path,
        voice: str,
        speed: float = 1.0,
        pitch: int = 0,
        volume: int = 100,
    ) -> Path:
        """Synthesize text to an audio file at output_path."""


class EdgeTTSEngine(TTSEngine):
    """Microsoft Edge online neural TTS engine via edge-tts."""

    engine_id = "edge-tts"
    display_name = "Edge TTS (Neural Online)"
    native_format = "mp3"
    supports_pitch = True
    supports_volume = True

    def __init__(self) -> None:
        self._cached_voices: list[VoiceInfo] | None = None

    async def list_voices(self, force_refresh: bool = False) -> list[VoiceInfo]:
        if self._cached_voices is not None and not force_refresh:
            return self._cached_voices

        try:
            import edge_tts

            raw_voices = await edge_tts.list_voices()
        except Exception as exc:
            logger.error("Failed to fetch Edge TTS voices: %s", exc)
            raise TTSError(
                "Could not retrieve online voices from Edge TTS. "
                "Please check your internet connection or switch to Offline (pyttsx3)."
            ) from exc

        voices: list[VoiceInfo] = []
        for v in raw_voices:
            short_name = v.get("ShortName", "")
            locale = v.get("Locale", "en-US")
            gender = v.get("Gender", "Neutral")
            friendly = v.get("FriendlyName", short_name)
            # Extract clean persona name if FriendlyName is long
            persona = short_name.split("-")[-1].replace("Neural", "") if "-" in short_name else friendly
            styles = v.get("StyleList") or []
            if isinstance(styles, str):
                styles = [styles]
            voices.append(
                VoiceInfo(
                    id=short_name,
                    name=persona or short_name,
                    language=locale,
                    gender=gender,
                    styles=list(styles),
                    engine=self.engine_id,
                )
            )

        voices.sort(key=lambda item: (item.language, item.name))
        self._cached_voices = voices
        return voices

    async def synthesize(
        self,
        text: str,
        output_path: Path,
        voice: str,
        speed: float = 1.0,
        pitch: int = 0,
        volume: int = 100,
    ) -> Path:
        if not text.strip():
            raise TTSError("Cannot synthesize empty text.")

        rate_pct = int(round((speed - 1.0) * 100))
        rate_str = f"{rate_pct:+d}%"
        pitch_str = f"{int(pitch):+d}Hz"
        vol_pct = max(-100, min(0, int(volume) - 100))
        vol_str = f"{vol_pct:+d}%"

        output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            import edge_tts

            communicate = edge_tts.Communicate(
                text=text,
                voice=voice,
                rate=rate_str,
                pitch=pitch_str,
                volume=vol_str,
            )
            await communicate.save(str(output_path))
        except Exception as exc:
            logger.error("Edge TTS synthesis failed: %s", exc)
            raise TTSError(
                f"Edge TTS synthesis failed: {exc}. "
                "Check your internet connection or try a different voice."
            ) from exc

        if not output_path.exists() or output_path.stat().st_size == 0:
            raise TTSError("Edge TTS produced an empty audio file.")
        return output_path


class Pyttsx3Engine(TTSEngine):
    """Offline system TTS engine powered by pyttsx3 (SAPI5 on Windows)."""

    engine_id = "pyttsx3"
    display_name = "pyttsx3 (Offline System)"
    native_format = "wav"
    supports_pitch = False
    supports_volume = True

    def __init__(self) -> None:
        self._cached_voices: list[VoiceInfo] | None = None

    async def list_voices(self, force_refresh: bool = False) -> list[VoiceInfo]:
        if self._cached_voices is not None and not force_refresh:
            return self._cached_voices

        def _fetch() -> list[VoiceInfo]:
            import pyttsx3

            engine = pyttsx3.init()
            raw = engine.getProperty("voices") or []
            result: list[VoiceInfo] = []
            for v in raw:
                langs = getattr(v, "languages", []) or []
                lang_str = "en-US"
                if langs:
                    first = langs[0]
                    lang_str = first.decode("utf-8", errors="ignore") if isinstance(first, bytes) else str(first)
                gender = getattr(v, "gender", None) or "Neutral"
                name = getattr(v, "name", v.id)
                result.append(
                    VoiceInfo(
                        id=v.id,
                        name=name,
                        language=lang_str or "en-US",
                        gender=str(gender).replace("VoiceGender", ""),
                        styles=[],
                        engine=self.engine_id,
                    )
                )
            try:
                engine.stop()
            except Exception:
                pass
            return result

        try:
            voices = await asyncio.to_thread(_fetch)
        except Exception as exc:
            logger.error("Failed to list pyttsx3 voices: %s", exc)
            raise TTSError(f"Offline TTS engine is unavailable: {exc}") from exc

        self._cached_voices = voices
        return voices

    async def synthesize(
        self,
        text: str,
        output_path: Path,
        voice: str,
        speed: float = 1.0,
        pitch: int = 0,
        volume: int = 100,
    ) -> Path:
        if not text.strip():
            raise TTSError("Cannot synthesize empty text.")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        def _run() -> None:
            import pyttsx3

            engine = pyttsx3.init()
            if voice:
                engine.setProperty("voice", voice)
            base_rate = 175
            engine.setProperty("rate", max(80, min(400, int(base_rate * speed))))
            engine.setProperty("volume", max(0.0, min(1.0, volume / 100.0)))
            engine.save_to_file(text, str(output_path))
            engine.runAndWait()
            try:
                engine.stop()
            except Exception:
                pass

        try:
            await asyncio.to_thread(_run)
        except Exception as exc:
            logger.error("pyttsx3 synthesis failed: %s", exc)
            raise TTSError(f"Offline TTS synthesis failed: {exc}") from exc

        if not output_path.exists() or output_path.stat().st_size == 0:
            raise TTSError("Offline TTS produced an empty audio file.")
        return output_path


class TTSEngineRegistry:
    """Registry managing available TTS engines."""

    def __init__(self) -> None:
        self._engines: dict[str, TTSEngine] = {}
        self.register(EdgeTTSEngine())
        self.register(Pyttsx3Engine())

    def register(self, engine: TTSEngine) -> None:
        """Register a TTS engine instance."""
        self._engines[engine.engine_id] = engine

    def get(self, engine_id: str) -> TTSEngine:
        """Retrieve a registered TTS engine by ID."""
        if engine_id not in self._engines:
            raise TTSError(f"Unknown TTS engine: '{engine_id}'.")
        return self._engines[engine_id]

    def list_engines(self) -> list[TTSEngine]:
        """Return all registered TTS engines."""
        return list(self._engines.values())
