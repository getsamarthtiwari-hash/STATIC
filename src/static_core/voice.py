"""Explicit, bounded local voice services. No background microphone capture is provided."""

from __future__ import annotations

import asyncio
import base64
import binascii
import os
import tempfile
import threading
import wave
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class VoiceError(RuntimeError):
    """A safe-to-report voice service failure."""


class Transcription(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    text: str
    language: str | None = None


class VoiceSession(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    session_id: UUID
    state: str
    started: bool


class VoiceStatus(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    enabled: bool
    input_available: bool
    output_available: bool
    capture_mode: str = "push_to_talk"
    audio_retention: bool = False
    recognition_device: str | None = None
    model_loaded: bool = False


class SpeechRecognizer(Protocol):
    def transcribe(self, wav_data: bytes) -> Transcription:
        """Transcribe a validated WAV payload locally."""


class SpeechSynthesizer(Protocol):
    def synthesize(self, text: str) -> bytes:
        """Return locally synthesized WAV audio."""


def validate_wav(data: bytes, *, max_seconds: int = 30) -> None:
    if not data or len(data) > 5 * 1024 * 1024:
        raise VoiceError("Audio must be between 1 byte and 5 MiB.")
    try:
        import io

        with wave.open(io.BytesIO(data), "rb") as source:
            if source.getnchannels() not in {1, 2}:
                raise VoiceError("Audio must be mono or stereo.")
            if source.getsampwidth() != 2:
                raise VoiceError("Audio must use 16-bit PCM samples.")
            if source.getframerate() not in {16000, 24000, 44100, 48000}:
                raise VoiceError("Audio sample rate must be 16, 24, 44.1, or 48 kHz.")
            if (
                source.getnframes() <= 0
                or source.getnframes() > source.getframerate() * max_seconds
            ):
                raise VoiceError("Audio duration must be no more than 30 seconds.")
    except (wave.Error, EOFError) as exc:
        raise VoiceError("Audio must be a valid PCM WAV file.") from exc


class FasterWhisperRecognizer:
    """Offline recognizer; accepts only an already-present local model directory."""

    def __init__(self, model_path: str, *, device: str = "auto") -> None:
        path = Path(model_path).expanduser()
        if not path.is_dir():
            raise VoiceError("The configured local speech model directory is unavailable.")
        if device not in {"auto", "cpu", "cuda"}:
            raise VoiceError("Voice device must be auto, cpu, or cuda.")
        self._model_path = path
        self._requested_device = device
        self._model = None
        self._load_lock = threading.Lock()
        self.device = device
        self.compute_type: str | None = None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def ensure_loaded(self) -> None:
        """Load the local speech model once, off the UI/API event loop."""
        if self._model is not None:
            return
        with self._load_lock:
            if self._model is not None:
                return
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise VoiceError("Install the optional local voice dependencies first.") from exc

            requested_device = self._requested_device
            if requested_device == "auto":
                try:
                    from ctranslate2 import get_cuda_device_count

                    requested_device = "cuda" if get_cuda_device_count() > 0 else "cpu"
                except Exception:
                    requested_device = "cpu"

            if requested_device == "cuda":
                try:
                    model = WhisperModel(
                        str(self._model_path), device="cuda", compute_type="float16"
                    )
                    self.device = "cuda"
                    self.compute_type = "float16"
                    self._model = model
                    return
                except Exception as exc:
                    if self._requested_device != "auto":
                        raise VoiceError(
                            "CUDA speech recognition could not be initialized."
                        ) from exc
                    try:
                        model = WhisperModel(
                            str(self._model_path), device="cpu", compute_type="int8"
                        )
                    except Exception as fallback_exc:
                        raise VoiceError(
                            "The local speech model could not be loaded."
                        ) from fallback_exc
                    self.device = "cpu"
                    self.compute_type = "int8"
                    self._model = model
                    return

            try:
                model = WhisperModel(str(self._model_path), device="cpu", compute_type="int8")
            except Exception as exc:
                raise VoiceError("The local speech model could not be loaded.") from exc
            self.device = "cpu"
            self.compute_type = "int8"
            self._model = model

    def transcribe(self, wav_data: bytes) -> Transcription:
        validate_wav(wav_data)
        self.ensure_loaded()
        path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as audio_file:
                path = audio_file.name
                audio_file.write(wav_data)
            segments, info = self._model.transcribe(path, beam_size=1, vad_filter=True)
            text = " ".join(segment.text.strip() for segment in segments).strip()
            return Transcription(text=text[:8000], language=info.language)
        except Exception as exc:
            raise VoiceError("Local speech recognition could not complete.") from exc
        finally:
            if path:
                try:
                    os.unlink(path)
                except OSError:
                    pass


class Pyttsx3Synthesizer:
    """Offline system-voice synthesizer that returns a temporary WAV payload."""

    def synthesize(self, text: str) -> bytes:
        if not text.strip() or len(text) > 4000:
            raise VoiceError("Speech text must contain 1–4,000 characters.")
        path = None
        try:
            import pyttsx3

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as audio_file:
                path = audio_file.name
            engine = pyttsx3.init()
            engine.save_to_file(text, path)
            engine.runAndWait()
            engine.stop()
            data = Path(path).read_bytes()
            if not data or len(data) > 10 * 1024 * 1024:
                raise VoiceError("Synthesized audio exceeded the output limit.")
            return data
        except VoiceError:
            raise
        except Exception as exc:
            raise VoiceError("Local speech synthesis could not complete.") from exc
        finally:
            if path:
                try:
                    os.unlink(path)
                except OSError:
                    pass


class VoiceController:
    """Single-session push-to-talk state; audio is never persisted by this service."""

    def __init__(
        self,
        recognizer: SpeechRecognizer | None = None,
        synthesizer: SpeechSynthesizer | None = None,
    ) -> None:
        self._recognizer = recognizer
        self._synthesizer = synthesizer
        self._active_session: UUID | None = None
        self._lock = asyncio.Lock()

    @property
    def status(self) -> VoiceStatus:
        return VoiceStatus(
            enabled=self._recognizer is not None or self._synthesizer is not None,
            input_available=self._recognizer is not None,
            output_available=self._synthesizer is not None,
            recognition_device=getattr(self._recognizer, "device", None),
            model_loaded=bool(getattr(self._recognizer, "loaded", self._recognizer is not None)),
        )

    async def start(self) -> VoiceSession:
        if self._recognizer is None:
            raise VoiceError("Local speech recognition is not configured.")
        ensure_loaded = getattr(self._recognizer, "ensure_loaded", None)
        if ensure_loaded is not None:
            await asyncio.to_thread(ensure_loaded)
        async with self._lock:
            if self._active_session is not None:
                raise VoiceError("A voice session is already active.")
            self._active_session = uuid4()
            return VoiceSession(session_id=self._active_session, state="listening", started=True)

    async def stop(self, session_id: UUID) -> VoiceSession:
        async with self._lock:
            if self._active_session != session_id:
                raise VoiceError("The voice session is not active.")
            self._active_session = None
            return VoiceSession(session_id=session_id, state="stopped", started=False)

    async def transcribe(self, session_id: UUID, wav_data: bytes) -> Transcription:
        validate_wav(wav_data)
        async with self._lock:
            if self._active_session != session_id:
                raise VoiceError("Start a voice session before submitting audio.")
            if self._recognizer is None:
                raise VoiceError("Local speech recognition is not configured.")
            recognizer = self._recognizer
        result = await asyncio.to_thread(recognizer.transcribe, wav_data)
        async with self._lock:
            if self._active_session != session_id:
                raise VoiceError("Voice transcription was cancelled.")
            self._active_session = None
        return result

    async def speak(self, text: str) -> bytes:
        if self._synthesizer is None:
            raise VoiceError("Local speech synthesis is not configured.")
        if not text.strip() or len(text) > 4000:
            raise VoiceError("Speech text must contain 1–4,000 characters.")
        return await asyncio.to_thread(self._synthesizer.synthesize, text)


class AudioInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: UUID
    audio_base64: str = Field(min_length=1, max_length=7_000_000)

    @field_validator("audio_base64")
    @classmethod
    def validate_base64(cls, value: str) -> str:
        try:
            decoded = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("audio_base64 must contain valid base64 data") from exc
        try:
            validate_wav(decoded)
        except VoiceError as exc:
            raise ValueError(str(exc)) from exc
        return value

    def audio_bytes(self) -> bytes:
        return base64.b64decode(self.audio_base64, validate=True)


class SpeakInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=4000)
