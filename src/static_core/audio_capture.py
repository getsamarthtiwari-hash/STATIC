"""Explicit, bounded microphone capture for push-to-talk desktop controls."""

from __future__ import annotations

import io
import threading
import wave
from collections.abc import Callable
from typing import Protocol


class AudioCaptureError(RuntimeError):
    """A safe-to-display microphone capture failure."""


class _InputStream(Protocol):
    def start(self) -> None: ...
    def stop(self) -> None: ...
    def close(self) -> None: ...


StreamFactory = Callable[..., _InputStream]


class MicrophoneCapture:
    """Capture mono 16 kHz PCM only while the caller holds the push-to-talk control."""

    def __init__(
        self,
        *,
        stream_factory: StreamFactory | None = None,
        sample_rate: int | None = None,
        max_seconds: int = 30,
    ) -> None:
        if sample_rate is not None and sample_rate not in {16000, 24000, 44100, 48000}:
            raise ValueError("Microphone capture requires a supported sample rate.")
        if max_seconds < 1:
            raise ValueError("Microphone capture duration must be positive.")
        self._requested_sample_rate = sample_rate
        self.sample_rate = sample_rate or 16000
        self.max_seconds = max_seconds
        self.max_frames = self.sample_rate * max_seconds
        self._stream_factory = stream_factory
        self._frames: list[bytes] = []
        self._frame_count = 0
        self._lock = threading.Lock()
        self._stream: _InputStream | None = None
        self._started = False

    def start(self) -> None:
        if self._started:
            raise AudioCaptureError("Microphone capture is already active.")
        factory = self._stream_factory
        if factory is None:
            try:
                import sounddevice
            except ImportError as exc:
                raise AudioCaptureError(
                    "Install STATIC's desktop extra to enable push-to-talk microphone input."
                ) from exc
            if self._requested_sample_rate is None:
                try:
                    device_info = sounddevice.query_devices(kind="input")
                    default_rate = int(round(device_info["default_samplerate"]))
                except Exception as exc:
                    raise AudioCaptureError(
                        "No usable microphone input device is available. Check Windows permissions."
                    ) from exc
                supported_rates = (16000, 24000, 44100, 48000)
                self.sample_rate = min(
                    supported_rates, key=lambda candidate: abs(candidate - default_rate)
                )
                self.max_frames = self.sample_rate * self.max_seconds
            factory = sounddevice.InputStream
        stream = None
        try:
            stream = factory(
                samplerate=self.sample_rate,
                channels=1,
                dtype="int16",
                callback=self._on_audio,
            )
            stream.start()
            self._stream = stream
            self._started = True
        except Exception as exc:
            if stream is not None:
                try:
                    stream.close()
                except Exception as cleanup_error:
                    exc.add_note(f"Microphone cleanup also failed: {cleanup_error}")
            self._stream = None
            raise AudioCaptureError(
                "Microphone could not start. Check Windows microphone permissions "
                "and device availability."
            ) from exc

    def _on_audio(self, data, frames: int, _time_info, _status) -> None:
        raw = bytes(data)
        with self._lock:
            remaining = self.max_frames - self._frame_count
            if remaining <= 0:
                return
            accepted = min(frames, remaining)
            self._frames.append(raw[: accepted * 2])
            self._frame_count += accepted

    def stop(self) -> bytes:
        stream, self._stream = self._stream, None
        if stream is None or not self._started:
            raise AudioCaptureError("Microphone capture is not active.")
        self._started = False
        stop_error = None
        try:
            stream.stop()
        except Exception as exc:
            stop_error = exc
        try:
            stream.close()
        except Exception as exc:
            if stop_error is None:
                stop_error = exc
        if stop_error is not None:
            raise AudioCaptureError("The microphone stream could not stop cleanly.") from stop_error
        with self._lock:
            pcm = b"".join(self._frames)
            self._frames.clear()
            self._frame_count = 0
        if not pcm:
            raise AudioCaptureError("No microphone audio was captured.")
        output = io.BytesIO()
        with wave.open(output, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(self.sample_rate)
            wav_file.writeframes(pcm)
        return output.getvalue()
