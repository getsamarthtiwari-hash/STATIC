import base64
import queue
import tkinter as tk

from PIL import Image

from static_core.screenshot_capture import ScreenshotCapture
from static_core.ui import StaticDesktopApp, split_speech_text


class DummyWidget:
    def __init__(self, value=""):
        self.value = value
        self.options = {}
        self.inserted = []

    def configure(self, **kwargs):
        self.options.update(kwargs)

    def get(self, *_args):
        return self.value

    def delete(self, *_args):
        self.value = ""

    def insert(self, *_args):
        self.inserted.append(_args)

    def see(self, *_args):
        return None

    def focus_set(self):
        return None

    def winfo_exists(self):
        return True

    def after(self, *_args):
        return None


class DummyVar:
    def __init__(self, value=None):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


def make_app(prompt=""):
    app = StaticDesktopApp.__new__(StaticDesktopApp)
    app.entry = DummyWidget(prompt)
    app.history = []
    app.attached_image_base64 = None
    app.attached_image_name = None
    app.attached_document_text = None
    app.attached_document_name = None
    app.document_extract_pending = False
    app.document_preview_window = None
    app.busy = False
    app.safety_stopped = False
    app.emergency_pending = False
    app.generation = 0
    app.session_id = None
    app.persist_memory = DummyVar(True)
    app.model_var = DummyVar("local-model")
    app.desktop_app_var = DummyVar("calculator")
    app.status = DummyVar("")
    app.voice_state = DummyVar("")
    app.voice_output_available = False
    app.auto_speak_replies = DummyVar(False)
    app.speech_active = False
    app._ptt_held = False
    app._capture = None
    app._voice_session_id = None
    app.mic_button = DummyWidget()
    app.events = queue.Queue()
    app.client = DummyWidget()
    app.requests = []

    def request(path, payload=None, **kwargs):
        app.requests.append((path, payload, kwargs))
        return {"ok": True}

    app.client.request = request
    app.send_button = DummyWidget()
    app.speak_button = DummyWidget()
    app.auto_speak_checkbox = DummyWidget()
    app.stop_speech_button = DummyWidget()
    app.attach_button = DummyWidget()
    app.capture_button = DummyWidget()
    app.document_button = DummyWidget()
    app.clear_attachment_button = DummyWidget()
    app.image_label = DummyWidget("No image attached")
    app.cancel_button = DummyWidget()
    app.research_button = DummyWidget()
    app.launch_button = DummyWidget()
    app.speak_button = DummyWidget()
    app.mic_button = DummyWidget()
    app.model_button = DummyWidget()
    app.model_box = DummyWidget()
    app.desktop_app_box = DummyWidget()
    app.workspace_enabled = False
    app.workspace_button = DummyWidget()
    app.research_enabled = False
    app.desktop_enabled = False
    app.memory_enabled = False
    app.models_available = False
    app.voice_input_available = False
    app.memory_checkbox = DummyWidget()
    app.history_button = DummyWidget()
    app.export_button = DummyWidget()
    app.calls = []
    app._background = lambda kind, operation: app.calls.append((kind, operation))
    app._append = lambda speaker, text: app.calls.append(("append", speaker, text))
    app._sync_controls = lambda: app.calls.append(("sync",))
    app._discard_active_voice = lambda: app.calls.append(("discard_voice",))
    return app


def test_sync_controls_disable_unavailable_capabilities():
    app = make_app()
    app.models_available = False
    app.research_enabled = False
    app.desktop_enabled = False
    app.voice_input_available = False
    app.voice_output_available = False
    app.memory_enabled = False
    app._sync_controls = StaticDesktopApp._sync_controls.__get__(app)

    app._sync_controls()

    assert app.send_button.options["state"] == tk.NORMAL
    assert app.capture_button.options["state"] == tk.NORMAL
    assert app.research_button.options["state"] == tk.DISABLED
    assert app.launch_button.options["state"] == tk.DISABLED
    assert app.speak_button.options["state"] == tk.DISABLED
    assert app.mic_button.options["state"] == tk.DISABLED
    assert app.model_box.options["state"] == tk.DISABLED
    assert app.memory_checkbox.options["state"] == tk.DISABLED


def test_sync_controls_reflect_available_capabilities_and_emergency_lock():
    app = make_app()
    app.models_available = True
    app.research_enabled = True
    app.desktop_enabled = True
    app.voice_input_available = True
    app.voice_output_available = True
    app.memory_enabled = True
    app._sync_controls = StaticDesktopApp._sync_controls.__get__(app)

    app._sync_controls()
    assert app.research_button.options["state"] == tk.NORMAL
    assert app.launch_button.options["state"] == tk.NORMAL
    assert app.speak_button.options["state"] == tk.NORMAL
    assert app.mic_button.options["state"] == tk.NORMAL
    assert app.history_button.options["state"] == tk.NORMAL

    app.safety_stopped = True
    app._sync_controls()
    assert app.send_button.options["state"] == tk.DISABLED
    assert app.capture_button.options["state"] == tk.DISABLED
    assert app.research_button.options["state"] == tk.DISABLED
    assert app.launch_button.options["state"] == tk.DISABLED
    assert app.mic_button.options["state"] == tk.DISABLED


def test_send_uses_explicit_persistence_and_snapshots_messages():
    app = make_app("  Hello STATIC  ")
    app._append = lambda speaker, text: app.calls.append((speaker, text))
    app._background = StaticDesktopApp._background.__get__(app)
    app.send()

    assert app.history == [{"role": "user", "content": "Hello STATIC"}]
    assert app.busy is True
    assert app.entry.value == ""
    assert app.cancel_button.options["state"] == tk.NORMAL
    kind, operation = app.events.get(timeout=1)
    assert kind == "chat:1"
    assert operation["ok"] is True
    assert app.requests[0][0] == "/v1/assistant/respond"
    assert app.requests[0][1]["persist"] is True


def test_send_ignores_empty_or_locked_prompt():
    app = make_app("   ")
    app.send()
    assert app.history == []
    assert app.calls == []
    app.entry.value = "Do not send"
    app.safety_stopped = True
    app.send()
    assert app.history == []


def test_research_uses_last_user_question_when_composer_is_empty():
    app = make_app("")
    app.history = [{"role": "user", "content": "Find local research sources"}]
    app.research()
    kind, operation = app.calls[1]
    assert kind == "research"
    operation()
    assert app.requests[0][1]["query"] == "Find local research sources"
    assert app.entry.value == ""


def test_research_rejects_too_short_query():
    app = make_app("x")
    app.research()
    assert app.calls[0][0] == "append"
    assert "research question" in app.calls[0][2]


def test_cancel_display_invalidates_pending_output_and_removes_unsent_user_turn():
    app = make_app()
    app.history = [{"role": "user", "content": "pending"}]
    app.busy = True
    app.generation = 4
    app.cancel_display = StaticDesktopApp.cancel_display.__get__(app)

    app.cancel_display()

    assert app.generation == 5
    assert app.busy is False
    assert app.history == []
    assert app.cancel_button.options["state"] == tk.DISABLED


def test_emergency_stop_locks_ui_immediately(monkeypatch):
    app = make_app()
    monkeypatch.setattr("static_core.ui.messagebox.askyesno", lambda *_args: True)
    app.emergency_stop = StaticDesktopApp.emergency_stop.__get__(app)
    app._apply_safety_state = lambda stopped: app.calls.append(("safety", stopped))

    app.emergency_stop()

    assert app.emergency_pending is True
    assert ("safety", True) in app.calls
    assert app.calls[-1][0] == "emergency"


def test_rearm_requires_confirmation(monkeypatch):
    app = make_app()
    monkeypatch.setattr("static_core.ui.messagebox.askyesno", lambda *_args: False)
    app.resume_safety = StaticDesktopApp.resume_safety.__get__(app)

    app.resume_safety()

    assert app.calls == []


def test_model_and_desktop_controls_submit_explicit_local_requests():
    app = make_app()
    app.select_model = StaticDesktopApp.select_model.__get__(app)
    app.preview_desktop = StaticDesktopApp.preview_desktop.__get__(app)

    app.select_model()
    app.preview_desktop()

    assert [call[0] for call in app.calls] == ["model", "desktop_preview"]


def test_send_uses_local_vision_endpoint_when_image_is_attached():
    app = make_app("Describe this picture")
    app.attached_image_base64 = "aGVsbG8="
    app.attached_image_name = "sample.png"
    app.send()

    assert app.history == [{"role": "user", "content": "Describe this picture"}]
    assert app.attached_image_base64 is None
    kind, operation = app.calls[-1]
    assert kind == "chat:1"
    operation()
    assert app.requests[0][0] == "/v1/vision/chat"
    assert app.requests[0][1]["image_base64"] == "aGVsbG8="
    assert app.requests[0][1]["messages"] == app.history


def test_screenshot_is_attached_only_after_review_and_discarded_by_emergency_stop():
    app = make_app()
    app._apply_safety_state = StaticDesktopApp._apply_safety_state.__get__(app)
    capture = ScreenshotCapture(
        data=b"normalized-screenshot",
        preview=Image.new("RGB", (64, 48)),
        width=64,
        height=48,
    )

    assert app.attached_image_base64 is None
    StaticDesktopApp._attach_screenshot_capture(app, capture)

    assert app.attached_image_base64 == base64.b64encode(capture.data).decode("ascii")
    assert app.attached_image_name == "screenshot.jpg"
    assert app.image_label.options["text"] == "Screenshot attached"

    app._apply_safety_state(True)

    assert app.attached_image_base64 is None
    assert app.attached_image_name is None
    assert app.image_label.options["text"] == "No attachment"


def test_document_is_attached_only_after_review_and_cleared_by_emergency_stop():
    app = make_app()
    app._apply_safety_state = StaticDesktopApp._apply_safety_state.__get__(app)

    assert app.attached_document_text is None
    StaticDesktopApp._attach_document_text(
        app,
        "Extracted document text.",
        "notes.txt",
    )

    assert app.attached_document_text == "Extracted document text."
    assert app.attached_document_name == "notes.txt"
    assert app.image_label.options["text"] == "Document: notes.txt"

    app._apply_safety_state(True)

    assert app.attached_document_text is None
    assert app.attached_document_name is None
    assert app.image_label.options["text"] == "No attachment"


def test_send_includes_reviewed_document_text_only_after_explicit_send():
    app = make_app("Summarize this document")
    app.attached_document_text = "The local report contains three findings."
    app.attached_document_name = "report.md"

    app.send()

    assert len(app.history) == 1
    message = app.history[0]["content"]
    assert "Summarize this document" in message
    assert "[Attached document: report.md]" in message
    assert "The local report contains three findings." in message
    assert "[Untrusted document content begins]" in message
    assert app.attached_document_text is None
    kind, operation = app.calls[-1]
    assert kind == "chat:1"
    operation()
    assert app.requests[0][0] == "/v1/assistant/respond"
    assert app.requests[0][1]["messages"][0]["content"] == message


def test_speech_chunks_respect_local_synthesis_limit_without_dropping_words():
    text = " ".join(f"word{i}" for i in range(1800))
    chunks = split_speech_text(text)

    assert len(chunks) > 1
    assert all(1 <= len(chunk) <= 4000 for chunk in chunks)
    assert " ".join(chunks) == text


def test_automatic_speech_is_opt_in_and_uses_local_client():
    app = make_app()
    app.voice_output_available = True
    spoken = []
    app.client.prepare_speech = lambda: app.calls.append(("prepare_speech",))
    app.client.speak = lambda text: spoken.append(text) or True

    StaticDesktopApp._maybe_speak_reply(app, "A reply")

    assert not any(call[0] == "speak" for call in app.calls)
    app.auto_speak_replies.set(True)
    StaticDesktopApp._maybe_speak_reply(app, "An opted-in spoken reply")

    assert app.speech_active is True
    kind, operation = app.calls[-1]
    assert kind == "speak"
    operation()
    assert spoken == ["An opted-in spoken reply"]


def test_stop_speech_requests_local_playback_cancellation():
    app = make_app()
    app.speech_active = True
    stopped = []
    app.client.stop_speaking = lambda: stopped.append(True)

    StaticDesktopApp.stop_speaking(app)

    assert stopped == [True]
    assert app.speech_active is True


def test_push_to_talk_release_anywhere_finishes_active_capture():
    app = make_app()
    app._ptt_held = True
    finished = []
    app.end_push_to_talk = lambda: finished.append(True)

    StaticDesktopApp._release_push_to_talk_anywhere(app)

    assert finished == [True]


def test_push_to_talk_release_anywhere_is_noop_when_not_held():
    app = make_app()
    finished = []
    app.end_push_to_talk = lambda: finished.append(True)

    StaticDesktopApp._release_push_to_talk_anywhere(app)

    assert finished == []


def test_escape_cancels_active_voice_capture_and_session():
    app = make_app()
    app._ptt_held = True

    result = StaticDesktopApp.cancel_push_to_talk(app)

    assert result == "break"
    assert ("discard_voice",) in app.calls
    assert app.status.value == "Voice capture cancelled"


def test_escape_without_active_voice_is_safe_noop():
    app = make_app()

    result = StaticDesktopApp.cancel_push_to_talk(app)

    assert result == "break"
    assert ("discard_voice",) not in app.calls


def test_late_voice_session_start_is_stopped_after_user_cancels():
    app = make_app()
    app.root = DummyWidget()
    app.root.after = lambda *_args: None
    app.events.put(("voice_started", {"session_id": "late-session"}))

    StaticDesktopApp._drain_events(app)

    assert app._voice_session_id is None
    assert app._capture is None
    assert app.mic_button.options["text"] == "Hold to talk"
    kind, operation = app.calls[-1]
    assert kind == "voice_stop"
    operation()
    assert app.requests[-1][0] == "/v1/voice/session/late-session/stop"


def test_escape_updates_voice_state_to_cancelled():
    app = make_app()
    app._ptt_held = True

    StaticDesktopApp.cancel_push_to_talk(app)

    assert app.voice_state.value == "Voice capture cancelled"


def test_discard_active_voice_stops_capture_and_local_session():
    app = make_app()
    del app._discard_active_voice

    class Capture:
        stopped = False

        def stop(self):
            self.stopped = True
            return b"discarded audio"

    capture = Capture()
    app._ptt_held = True
    app._capture = capture
    app._voice_session_id = "active-session"

    StaticDesktopApp._discard_active_voice(app)

    assert capture.stopped is True
    assert app._capture is None
    assert app._voice_session_id is None
    assert app._ptt_held is False
    assert app.mic_button.options["text"] == "Hold to talk"
    kind, operation = app.calls[-1]
    assert kind == "voice_stop"
    operation()
    assert app.requests[-1][0] == "/v1/voice/session/active-session/stop"


def test_workspace_button_remains_discoverable_but_emergency_stop_disables_it():
    app = make_app()
    app.workspace_enabled = False
    app._sync_controls = StaticDesktopApp._sync_controls.__get__(app)

    app._sync_controls()
    assert app.workspace_button.options["state"] == tk.NORMAL

    app.safety_stopped = True
    app._sync_controls()
    assert app.workspace_button.options["state"] == tk.DISABLED


def test_workspace_preview_uses_deterministic_api_and_includes_empty_file_content():
    app = make_app()
    app.workspace_enabled = True
    app.workspace_command_entry = DummyWidget("create workspace file empty.txt")
    app.workspace_content = DummyWidget("")
    app.workspace_hash_entry = DummyWidget("")
    app.workspace_confirm_button = DummyWidget()
    app.workspace_result = DummyWidget()
    app.workspace_pending_preview = {"token": "old-token"}
    app.preview_workspace_command = StaticDesktopApp.preview_workspace_command.__get__(app)

    app.preview_workspace_command()

    assert app.workspace_pending_preview is None
    assert app.workspace_confirm_button.options["state"] == tk.DISABLED
    kind, operation = app.calls[-1]
    assert kind == "workspace_preview"
    operation()
    assert app.requests[-1][0] == "/v1/workspace/assistant-preview"
    assert app.requests[-1][1] == {
        "text": "create workspace file empty.txt",
        "content": "",
    }


def test_workspace_confirmation_requires_matching_preview_and_user_approval(monkeypatch):
    app = make_app()
    app.workspace_pending_preview = {
        "preview": {"token": "one-use-preview-token-123456"},
        "confirmation_endpoint": "/v1/workspace/execute-create",
    }
    app.workspace_confirm_button = DummyWidget()
    app.workspace_window = None
    app.confirm_workspace_action = StaticDesktopApp.confirm_workspace_action.__get__(app)

    monkeypatch.setattr("static_core.ui.messagebox.askyesno", lambda *_args, **_kwargs: False)
    app.confirm_workspace_action()
    assert app.workspace_pending_preview is not None
    assert app.calls == []

    monkeypatch.setattr("static_core.ui.messagebox.askyesno", lambda *_args, **_kwargs: True)
    app.confirm_workspace_action()
    assert app.workspace_pending_preview is None
    assert app.workspace_confirm_button.options["state"] == tk.DISABLED
    kind, operation = app.calls[-1]
    assert kind == "workspace_execute"
    operation()
    assert app.requests[-1][0] == "/v1/workspace/execute-create"
    assert app.requests[-1][1] == {"token": "one-use-preview-token-123456"}


def test_workspace_confirmation_rejects_unknown_confirmation_endpoint(monkeypatch):
    app = make_app()
    app.workspace_pending_preview = {
        "preview": {"token": "one-use-preview-token-123456"},
        "confirmation_endpoint": "/v1/actions/execute",
    }
    app.workspace_confirm_button = DummyWidget()
    app.confirm_workspace_action = StaticDesktopApp.confirm_workspace_action.__get__(app)

    monkeypatch.setattr("static_core.ui.messagebox.askyesno", lambda *_args, **_kwargs: True)
    app.confirm_workspace_action()

    assert app.calls == []
    assert app.workspace_pending_preview is not None


def test_workspace_preview_event_keeps_token_and_confirmation_endpoint_together():
    app = make_app()
    app.root = DummyWidget()
    app.workspace_window = DummyWidget()
    app.workspace_result = DummyWidget()
    app.workspace_confirm_button = DummyWidget()
    response = {
        "operation": "create",
        "preview": {"token": "one-use-preview-token-123456"},
        "confirmation_endpoint": "/v1/workspace/execute-create",
        "preview_only": True,
        "execution_started": False,
        "permission_granted": False,
    }
    app.events.put(("workspace_preview", response))

    StaticDesktopApp._drain_events(app)

    assert app.workspace_pending_preview == response
    assert app.workspace_confirm_button.options["state"] == tk.NORMAL



def test_workspace_read_result_prepares_hash_checked_edit_fields():
    app = make_app()
    app.root = DummyWidget()
    app.workspace_window = DummyWidget()
    app.workspace_result = DummyWidget()
    app.workspace_confirm_button = DummyWidget()
    app.workspace_command_entry = DummyWidget()
    app.workspace_content = DummyWidget()
    app.workspace_hash_entry = DummyWidget()
    digest = "a" * 64
    app.events.put(
        (
            "workspace_preview",
            {
                "operation": "read",
                "result": {
                    "path": "notes/CaseSensitive.txt",
                    "content": "Original contents",
                    "sha256": digest,
                    "byte_count": 17,
                },
                "preview_only": True,
                "execution_started": False,
                "permission_granted": False,
            },
        )
    )

    StaticDesktopApp._drain_events(app)

    assert app.workspace_command_entry.inserted[-1] == (
        0,
        "edit workspace file notes/CaseSensitive.txt",
    )
    assert app.workspace_content.inserted[-1] == ("1.0", "Original contents")
    assert app.workspace_hash_entry.inserted[-1] == (0, digest)
    assert app.workspace_confirm_button.options["state"] == tk.DISABLED
