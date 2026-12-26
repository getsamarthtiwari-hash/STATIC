import json
import sys
from types import ModuleType

from static_core.ui import StaticClient, split_speech_text


class FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self) -> bytes:
        return self.payload


def test_static_client_speaks_long_responses_in_api_bounded_chunks(monkeypatch):
    requests = []
    played = []
    winsound = ModuleType("winsound")
    winsound.SND_MEMORY = 4
    winsound.PlaySound = lambda sound, flags: played.append((sound, flags))
    monkeypatch.setitem(sys.modules, "winsound", winsound)

    def fake_urlopen(request, timeout):
        requests.append((json.loads(request.data)["text"], timeout))
        return FakeResponse(b"local-wav")

    monkeypatch.setattr("static_core.ui.urlopen", fake_urlopen)
    client = StaticClient("http://127.0.0.1:8765")
    client.prepare_speech()

    text = " ".join(f"word{i}" for i in range(1600))
    assert client.speak(text) is True

    assert len(requests) > 1
    assert all(1 <= len(chunk) <= 4000 for chunk, _timeout in requests)
    assert len(played) == len(requests)
    assert all(flags == winsound.SND_MEMORY for _audio, flags in played)
    assert " ".join(chunk for chunk, _timeout in requests) == text


def test_static_client_can_cancel_playback_with_none_sound(monkeypatch):
    calls = []
    winsound = ModuleType("winsound")
    winsound.PlaySound = lambda sound, flags: calls.append((sound, flags))
    monkeypatch.setitem(sys.modules, "winsound", winsound)

    client = StaticClient()
    assert client.stop_speaking() is True

    assert calls == [(None, 0)]
    assert client._speech_stop_event.is_set()


def test_split_speech_text_handles_empty_and_invalid_chunk_sizes():
    assert split_speech_text("   ") == []
    try:
        split_speech_text("hello", 0)
    except ValueError as exc:
        assert "positive" in str(exc)
    else:
        raise AssertionError("A zero speech chunk size must be rejected.")
