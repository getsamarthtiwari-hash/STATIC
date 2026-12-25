import io
import wave

import pytest

from static_core.audio_capture import AudioCaptureError, MicrophoneCapture


class FakeStream:
    def __init__(self, **kwargs):
        self.callback = kwargs["callback"]
        self.stopped = False
        self.closed = False

    def start(self):
        self.callback(b"\x01\x00" * 160, 160, None, None)

    def stop(self):
        self.stopped = True

    def close(self):
        self.closed = True


def test_push_to_talk_capture_returns_bounded_pcm_wav():
    stream = None

    def factory(**kwargs):
        nonlocal stream
        stream = FakeStream(**kwargs)
        return stream

    capture = MicrophoneCapture(stream_factory=factory)
    capture.start()
    payload = capture.stop()

    with wave.open(io.BytesIO(payload), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        assert wav_file.getframerate() == 16000
        assert wav_file.getnframes() == 160
    assert stream.stopped and stream.closed


def test_capture_rejects_stop_before_start():
    with pytest.raises(AudioCaptureError, match="not active"):
        MicrophoneCapture(stream_factory=lambda **kwargs: FakeStream(**kwargs)).stop()


def test_capture_rejects_empty_audio():
    class EmptyStream(FakeStream):
        def start(self):
            pass

    capture = MicrophoneCapture(stream_factory=lambda **kwargs: EmptyStream(**kwargs))
    capture.start()
    with pytest.raises(AudioCaptureError, match="No microphone audio"):
        capture.stop()


def test_capture_caps_audio_at_configured_duration():
    class LongStream(FakeStream):
        def start(self):
            self.callback(b"\x02\x00" * 20000, 20000, None, None)

    capture = MicrophoneCapture(
        stream_factory=lambda **kwargs: LongStream(**kwargs),
        max_seconds=1,
    )
    capture.start()
    payload = capture.stop()
    with wave.open(io.BytesIO(payload), "rb") as wav_file:
        assert wav_file.getnframes() == 16000


def test_capture_rejects_invalid_duration():
    with pytest.raises(ValueError, match="duration must be positive"):
        MicrophoneCapture(max_seconds=0)


def test_capture_uses_supported_rate_near_default_microphone_rate(monkeypatch):
    import sys
    from types import ModuleType

    class RateStream(FakeStream):
        def start(self):
            self.callback(b"\x03\x00" * 441, 441, None, None)

    sounddevice = ModuleType("sounddevice")
    sounddevice.query_devices = lambda kind: {"default_samplerate": 44100}
    sounddevice.InputStream = RateStream
    monkeypatch.setitem(sys.modules, "sounddevice", sounddevice)

    capture = MicrophoneCapture()
    capture.start()
    payload = capture.stop()
    with wave.open(io.BytesIO(payload), "rb") as wav_file:
        assert wav_file.getframerate() == 44100
