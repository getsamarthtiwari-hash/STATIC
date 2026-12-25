import asyncio
import base64
import io
import time
import wave
from uuid import uuid4

import pytest

from static_core.voice import (
    Transcription,
    VoiceController,
    VoiceError,
    validate_wav,
)


def make_wav(seconds: int = 1) -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(16000)
        target.writeframes(b"\x00\x00" * 16000 * seconds)
    return output.getvalue()


class FakeRecognizer:
    def transcribe(self, wav_data: bytes) -> Transcription:
        validate_wav(wav_data)
        return Transcription(text="hello", language="en")


class FakeSynthesizer:
    def synthesize(self, text: str) -> bytes:
        return text.encode()


def test_valid_wav_is_accepted() -> None:
    validate_wav(make_wav())


def test_audio_duration_is_bounded() -> None:
    with pytest.raises(VoiceError, match="30 seconds"):
        validate_wav(make_wav(31))


def test_invalid_audio_is_rejected() -> None:
    with pytest.raises(VoiceError):
        validate_wav(b"not a wav")


@pytest.mark.asyncio
async def test_push_to_talk_session_transcribes_once() -> None:
    controller = VoiceController(FakeRecognizer(), FakeSynthesizer())
    session = await controller.start()
    result = await controller.transcribe(session.session_id, make_wav())
    assert result.text == "hello"
    with pytest.raises(VoiceError, match="Start a voice session"):
        await controller.transcribe(session.session_id, make_wav())


@pytest.mark.asyncio
async def test_session_can_be_stopped_and_stale_id_rejected() -> None:
    controller = VoiceController(FakeRecognizer())
    session = await controller.start()
    stopped = await controller.stop(session.session_id)
    assert stopped.state == "stopped"
    with pytest.raises(VoiceError, match="not active"):
        await controller.stop(session.session_id)


@pytest.mark.asyncio
async def test_only_one_session_can_be_active() -> None:
    controller = VoiceController(FakeRecognizer())
    await controller.start()
    with pytest.raises(VoiceError, match="already active"):
        await controller.start()


@pytest.mark.asyncio
async def test_unconfigured_recognizer_and_synthesizer_fail_closed() -> None:
    controller = VoiceController()
    with pytest.raises(VoiceError, match="not configured"):
        await controller.start()
    with pytest.raises(VoiceError, match="not configured"):
        await controller.speak("hello")


@pytest.mark.asyncio
async def test_synthesis_is_bounded_and_local_adapter_is_called() -> None:
    controller = VoiceController(synthesizer=FakeSynthesizer())
    assert await controller.speak("hello") == b"hello"
    with pytest.raises(VoiceError, match="4,000"):
        await controller.speak("x" * 4001)


def test_audio_input_validates_base64_and_wav() -> None:
    from static_core.voice import AudioInput

    payload = AudioInput(session_id=uuid4(), audio_base64=base64.b64encode(make_wav()).decode())
    assert payload.audio_bytes().startswith(b"RIFF")
    with pytest.raises(ValueError):
        AudioInput(session_id=uuid4(), audio_base64="not-base64")


@pytest.mark.asyncio
async def test_stop_interrupts_in_flight_transcription_result() -> None:
    class SlowRecognizer:
        def transcribe(self, wav_data: bytes) -> Transcription:
            time.sleep(0.1)
            return Transcription(text="must be discarded")

    controller = VoiceController(SlowRecognizer())
    session = await controller.start()
    task = asyncio.create_task(controller.transcribe(session.session_id, make_wav()))
    await asyncio.sleep(0.01)
    await controller.stop(session.session_id)
    with pytest.raises(VoiceError, match="cancelled"):
        await task


def test_missing_local_speech_model_directory_fails_closed(tmp_path) -> None:
    from static_core.voice import FasterWhisperRecognizer

    with pytest.raises(VoiceError, match="directory is unavailable"):
        FasterWhisperRecognizer(str(tmp_path / "missing-model"))
