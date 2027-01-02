"""Polished local JARVIS desktop console with explicit push-to-talk controls."""

from __future__ import annotations

import base64
import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from PIL import Image, ImageTk

from static_core.audio_capture import AudioCaptureError, MicrophoneCapture
from static_core.screenshot_capture import ScreenshotCaptureError, capture_primary_screen


def split_speech_text(text: str, max_chars: int = 4000) -> list[str]:
    """Split long local speech into bounded chunks without dropping words."""
    if max_chars < 1:
        raise ValueError("Speech chunk size must be positive.")
    remaining = text.strip()
    chunks: list[str] = []
    while remaining:
        if len(remaining) <= max_chars:
            chunks.append(remaining)
            break
        boundary = remaining.rfind(" ", 0, max_chars + 1)
        if boundary < max_chars // 2:
            boundary = max_chars
        chunks.append(remaining[:boundary].strip())
        remaining = remaining[boundary:].lstrip()
    return chunks


def can_regenerate_reply(
    history: list[dict[str, str]], *, last_turn_had_image: bool = False
) -> bool:
    """Return whether the current text-only conversation has a reply to regenerate."""
    return (
        not last_turn_had_image
        and len(history) >= 2
        and history[-1].get("role") == "assistant"
        and history[-2].get("role") == "user"
    )


def format_chat_export(history: list[dict[str, str]]) -> str:
    """Format the current in-memory conversation as a portable Markdown transcript."""
    labels = {"user": "You", "assistant": "STATIC"}
    sections = ["# STATIC conversation", ""]
    for item in history:
        role = labels.get(item.get("role", ""), "Message")
        content = str(item.get("content", "")).strip()
        if content:
            sections.extend([f"## {role}", "", content, ""])
    return "\n".join(sections).rstrip() + "\n"


class StaticClient:
    def __init__(
        self, base_url: str = "http://127.0.0.1:8765", *, api_token: str | None = None
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_token = api_token
        self._speech_stop_event = threading.Event()

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_token:
            headers["Authorization"] = f"Bearer {self.api_token}"
        return headers

    def request(
        self,
        path: str,
        payload: dict | None = None,
        *,
        timeout: float = 65,
        method: str | None = None,
    ) -> object:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=data,
            headers=self._headers(),
            method=method or ("GET" if payload is None else "POST"),
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                detail = json.loads(exc.read().decode("utf-8")).get("detail", str(exc))
            except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
                detail = str(exc)
            raise RuntimeError(f"STATIC API {exc.code}: {detail}") from exc

    def prepare_speech(self) -> None:
        """Arm one new user-authorized local speech playback operation."""
        self._speech_stop_event.clear()

    def speak(self, text: str) -> bool:
        import winsound

        for chunk in split_speech_text(text):
            if self._speech_stop_event.is_set():
                return False
            request = Request(
                self.base_url + "/v1/voice/speak",
                data=json.dumps({"text": chunk}).encode("utf-8"),
                headers=self._headers(),
                method="POST",
            )
            with urlopen(request, timeout=30) as response:
                audio = response.read()
            if self._speech_stop_event.is_set():
                return False
            winsound.PlaySound(audio, winsound.SND_MEMORY)
        return not self._speech_stop_event.is_set()

    def stop_speaking(self) -> bool:
        self._speech_stop_event.set()
        try:
            import winsound
        except ImportError:
            return False
        try:
            winsound.PlaySound(None, 0)
        except RuntimeError:
            return False
        return True


class StaticDesktopApp:
    def __init__(self, root: tk.Tk, client: StaticClient | None = None) -> None:
        self.root = root
        self.root.title("STATIC | Private Intelligence")
        self.root.geometry("1440x900")
        self.root.minsize(1024, 720)
        self.root.configure(background="#0b1020")
        self.client = client or StaticClient()
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.history: list[dict[str, str]] = []
        self.last_turn_had_image = False
        self.regenerating = False
        self.attached_image_base64: str | None = None
        self.attached_image_name: str | None = None
        self.attached_document_text: str | None = None
        self.attached_document_name: str | None = None
        self.document_preview_window: tk.Toplevel | None = None
        self.document_extract_pending = False
        self.screenshot_preview_window: tk.Toplevel | None = None
        self.screenshot_preview_photo: ImageTk.PhotoImage | None = None
        self.session_id: str | None = None
        self.persist_memory = tk.BooleanVar(value=False)
        self.model_var = tk.StringVar()
        self.desktop_app_var = tk.StringVar(value="calculator")
        self.generation = 0
        self.busy = False
        self.safety_stopped = False
        self.emergency_pending = False
        self.memory_enabled = False
        self.research_enabled = False
        self.desktop_enabled = False
        self.windows_inspection_available = False
        self.windows_inspection_window: tk.Toplevel | None = None
        self.voice_input_available = False
        self.voice_output_available = False
        self.auto_speak_replies = tk.BooleanVar(value=False)
        self.speech_active = False
        self.models_available = False
        self.saved_conversations: list[dict[str, str]] = []
        self.task_window: tk.Toplevel | None = None
        self.task_listbox: tk.Listbox | None = None
        self.task_details: tk.Text | None = None
        self.task_plan_preview: tk.Text | None = None
        self.task_goal_entry: ttk.Entry | None = None
        self.task_create_button: ttk.Button | None = None
        self.task_records: list[dict] = []
        self.task_plan_payload: dict | None = None
        self.task_history_enabled = False
        self.task_history_label: ttk.Label | None = None
        self.workspace_enabled = False
        self.workspace_window: tk.Toplevel | None = None
        self.workspace_command_entry: ttk.Entry | None = None
        self.workspace_content: tk.Text | None = None
        self.workspace_hash_entry: ttk.Entry | None = None
        self.workspace_result: tk.Text | None = None
        self.workspace_confirm_button: ttk.Button | None = None
        self.workspace_pending_preview: dict | None = None
        self.conversation_window: tk.Toplevel | None = None
        self.conversation_listbox: tk.Listbox | None = None
        self._ptt_held = False
        self._voice_session_id: str | None = None
        self._capture: MicrophoneCapture | None = None
        self._build()
        self._sync_controls()
        self.root.after(100, self._drain_events)
        self.refresh()

    def _build(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background="#0b1020")
        style.configure("TLabel", background="#0b1020", foreground="#dbe4f0")
        style.configure("Subtle.TLabel", foreground="#94a3b8")
        style.configure(
            "TButton",
            background="#1e293b",
            foreground="#e2e8f0",
            borderwidth=0,
            padding=(11, 7),
        )
        style.map(
            "TButton",
            background=[("active", "#334155"), ("disabled", "#172033")],
            foreground=[("disabled", "#64748b")],
        )
        style.configure(
            "Accent.TButton",
            background="#2563eb",
            foreground="#ffffff",
            font=("Segoe UI Semibold", 10),
        )
        style.map("Accent.TButton", background=[("active", "#1d4ed8")])
        style.configure(
            "Danger.TButton",
            background="#7f1d1d",
            foreground="#ffffff",
            font=("Segoe UI Semibold", 9),
        )
        style.map("Danger.TButton", background=[("active", "#991b1b")])
        style.configure(
            "TEntry",
            fieldbackground="#111b2e",
            foreground="#e2e8f0",
            insertcolor="#e2e8f0",
            padding=9,
        )
        style.configure(
            "TCombobox",
            fieldbackground="#111b2e",
            background="#1e293b",
            foreground="#e2e8f0",
            arrowcolor="#cbd5e1",
            padding=6,
        )
        style.configure("TCheckbutton", background="#0b1020", foreground="#cbd5e1")
        style.map("TCheckbutton", background=[("active", "#0b1020")])

        shell = ttk.Frame(self.root, padding=20)
        shell.pack(fill=tk.BOTH, expand=True)
        header = ttk.Frame(shell)
        header.pack(fill=tk.X)
        brand = ttk.Frame(header)
        brand.pack(side=tk.LEFT)
        ttk.Label(brand, text="STATIC", font=("Segoe UI", 24, "bold")).pack(anchor=tk.W)
        ttk.Label(
            brand,
            text="PRIVATE INTELLIGENCE • RUNNING LOCALLY",
            style="Subtle.TLabel",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor=tk.W, pady=(1, 0))
        self.status = tk.StringVar(value="Connecting to your local assistant…")
        ttk.Label(
            header, textvariable=self.status, style="Subtle.TLabel", font=("Segoe UI", 9)
        ).pack(side=tk.RIGHT, anchor=tk.CENTER)

        toolbar = ttk.Frame(shell)
        toolbar.pack(fill=tk.X, pady=(20, 12))
        ttk.Label(toolbar, text="LOCAL MODEL", style="Subtle.TLabel").pack(side=tk.LEFT)
        self.model_box = ttk.Combobox(
            toolbar, textvariable=self.model_var, state="readonly", width=34
        )
        self.model_box.pack(side=tk.LEFT, padx=(10, 8))
        self.model_button = ttk.Button(toolbar, text="Select model", command=self.select_model)
        self.model_button.pack(side=tk.LEFT)
        self.recommend_button = ttk.Button(
            toolbar, text="Recommend model", command=self.recommend_model
        )
        self.recommend_button.pack(side=tk.LEFT, padx=(8, 0))

        desktop_toolbar = ttk.Frame(shell)
        desktop_toolbar.pack(fill=tk.X, pady=(0, 14))
        ttk.Label(desktop_toolbar, text="DESKTOP TOOLS", style="Subtle.TLabel").pack(side=tk.LEFT)
        self.desktop_app_box = ttk.Combobox(
            desktop_toolbar,
            textvariable=self.desktop_app_var,
            state="readonly",
            values=("calculator", "notepad", "paint"),
            width=18,
        )
        self.desktop_app_box.pack(side=tk.LEFT, padx=(10, 8))
        self.launch_button = ttk.Button(
            desktop_toolbar, text="Preview app launch", command=self.preview_desktop
        )
        self.launch_button.pack(side=tk.LEFT)
        self.inspect_windows_button = ttk.Button(
            desktop_toolbar,
            text="Inspect windows",
            command=self.inspect_windows,
            state=tk.DISABLED,
        )
        self.inspect_windows_button.pack(side=tk.LEFT, padx=(8, 0))

        conversation = ttk.Frame(shell)
        conversation.pack(fill=tk.BOTH, expand=True)
        self.chat = tk.Text(
            conversation,
            wrap=tk.WORD,
            state=tk.DISABLED,
            font=("Segoe UI", 10),
            background="#101a2c",
            foreground="#dbe4f0",
            insertbackground="#e2e8f0",
            selectbackground="#1d4ed8",
            relief=tk.FLAT,
            padx=18,
            pady=16,
            spacing1=3,
            spacing3=12,
            borderwidth=0,
        )
        scrollbar = ttk.Scrollbar(conversation, orient=tk.VERTICAL, command=self.chat.yview)
        self.chat.configure(yscrollcommand=scrollbar.set)
        self.chat.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.chat.tag_configure("speaker_user", foreground="#60a5fa", font=("Segoe UI", 9, "bold"))
        self.chat.tag_configure(
            "speaker_static", foreground="#a78bfa", font=("Segoe UI", 9, "bold")
        )
        self.chat.tag_configure("speaker_info", foreground="#34d399", font=("Segoe UI", 9, "bold"))
        self.chat.tag_configure("body", foreground="#dbe4f0")

        attachment_bar = ttk.Frame(shell)
        attachment_bar.pack(fill=tk.X, pady=(14, 6))
        self.attach_button = ttk.Button(attachment_bar, text="＋  Image", command=self.attach_image)
        self.attach_button.pack(side=tk.LEFT)
        self.capture_button = ttk.Button(
            attachment_bar, text="Capture screen", command=self.capture_screenshot
        )
        self.capture_button.pack(side=tk.LEFT, padx=(8, 0))
        self.document_button = ttk.Button(
            attachment_bar, text="＋  Document", command=self.attach_document
        )
        self.document_button.pack(side=tk.LEFT, padx=(8, 0))
        self.image_label = ttk.Label(
            attachment_bar, text="No attachment selected", style="Subtle.TLabel"
        )
        self.image_label.pack(side=tk.LEFT, padx=(14, 0))
        self.clear_attachment_button = ttk.Button(
            attachment_bar, text="Remove", command=self.clear_attachment, state=tk.DISABLED
        )
        self.clear_attachment_button.pack(side=tk.LEFT, padx=(8, 0))

        composer = ttk.Frame(shell)
        composer.pack(fill=tk.X, pady=(0, 0))
        self.entry = ttk.Entry(composer, font=("Segoe UI", 12))
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=10)
        self.entry.bind("<Return>", lambda _event: self.send())
        self.send_button = ttk.Button(
            composer, text="Send  ➤", style="Accent.TButton", command=self.send
        )
        self.send_button.pack(side=tk.LEFT, padx=(10, 0))
        self.research_button = ttk.Button(composer, text="Research", command=self.research)
        self.research_button.pack(side=tk.LEFT, padx=(8, 0))
        self.cancel_button = ttk.Button(
            composer,
            text="Cancel",
            command=self.cancel_display,
            state=tk.DISABLED,
        )
        self.cancel_button.pack(side=tk.LEFT, padx=(8, 0))

        voice_row = ttk.Frame(shell)
        voice_row.pack(fill=tk.X, pady=(10, 0))
        self.mic_button = ttk.Button(voice_row, text="Hold to talk", command=lambda: None)
        self.mic_button.pack(side=tk.LEFT)
        self.mic_button.bind("<ButtonPress-1>", self.begin_push_to_talk)
        self.mic_button.bind("<ButtonRelease-1>", self.end_push_to_talk)
        self.root.bind_all("<ButtonRelease-1>", self._release_push_to_talk_anywhere, add="+")
        self.root.bind("<Escape>", self.cancel_push_to_talk)
        self.root.bind("<Control-n>", self._shortcut_new_conversation)
        self.root.bind("<Control-r>", self._shortcut_regenerate)
        self.root.bind("<Control-e>", self._shortcut_export_chat)
        ttk.Label(
            voice_row,
            text=(
                "Microphone is active only while this button is held. Release anywhere to finish, "
                "or press Esc to cancel. Transcripts are never sent automatically."
            ),
            style="Subtle.TLabel",
            font=("Segoe UI", 9),
        ).pack(side=tk.LEFT, padx=(10, 0))
        self.voice_state = tk.StringVar(value="Voice idle")
        self.auto_speak_checkbox = ttk.Checkbutton(
            voice_row,
            text="Speak replies automatically",
            variable=self.auto_speak_replies,
        )
        self.auto_speak_checkbox.pack(side=tk.LEFT, padx=(12, 0))
        self.stop_speech_button = ttk.Button(
            voice_row, text="Stop speech", command=self.stop_speaking, state=tk.DISABLED
        )
        self.stop_speech_button.pack(side=tk.RIGHT, padx=(8, 0))
        ttk.Label(voice_row, textvariable=self.voice_state, style="Subtle.TLabel").pack(
            side=tk.RIGHT
        )

        footer = ttk.Frame(shell)
        footer.pack(fill=tk.X, pady=(16, 0))
        ttk.Button(footer, text="Refresh", command=self.refresh).pack(side=tk.LEFT)
        self.new_chat_button = ttk.Button(footer, text="New chat", command=self.new_conversation)
        self.new_chat_button.pack(side=tk.LEFT, padx=(8, 0))
        self.regenerate_button = ttk.Button(
            footer, text="Regenerate reply", command=self.regenerate_last_reply
        )
        self.regenerate_button.pack(side=tk.LEFT, padx=(8, 0))
        self.export_chat_button = ttk.Button(
            footer, text="Export chat", command=self.export_current_chat
        )
        self.export_chat_button.pack(side=tk.LEFT, padx=(8, 0))
        self.speak_button = ttk.Button(footer, text="Speak last reply", command=self.speak_last)
        self.speak_button.pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(footer, text="Activity", command=self.show_activity).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(footer, text="System", command=self.show_system_metrics).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        self.tasks_button = ttk.Button(footer, text="Tasks", command=self.open_tasks)
        self.tasks_button.pack(side=tk.LEFT, padx=(8, 0))
        self.workspace_button = ttk.Button(footer, text="Workspace", command=self.open_workspace)
        self.workspace_button.pack(side=tk.LEFT, padx=(8, 0))
        self.history_button = ttk.Button(
            footer,
            text="Conversations",
            command=self.open_conversations,
        )
        self.history_button.pack(side=tk.LEFT, padx=(8, 0))
        self.export_button = ttk.Button(footer, text="Export memory", command=self.export_memory)
        self.export_button.pack(side=tk.LEFT, padx=(8, 0))
        self.memory_checkbox = ttk.Checkbutton(
            footer, text="Save conversation locally", variable=self.persist_memory
        )
        self.memory_checkbox.pack(side=tk.LEFT, padx=(14, 0))
        ttk.Button(footer, text="Re-arm", command=self.resume_safety).pack(
            side=tk.RIGHT, padx=(8, 0)
        )
        self.emergency_button = ttk.Button(
            footer, text="Emergency stop", style="Danger.TButton", command=self.emergency_stop
        )
        self.emergency_button.pack(side=tk.RIGHT)
        ttk.Label(
            shell,
            text=(
                "LOCAL-FIRST  •  MODEL OUTPUT IS TEXT ONLY  •  DESKTOP ACTIONS REQUIRE "
                "VISIBLE CONFIRMATION  •  MEMORY SAVING IS OFF BY DEFAULT"
            ),
            style="Subtle.TLabel",
            font=("Segoe UI", 8),
        ).pack(anchor=tk.W, pady=(14, 0))

    @staticmethod
    def _format_research(value: dict) -> str:
        lines = [f"Question: {value.get('query', '')}", ""]
        for agent in value.get("agents", []):
            lines.append(
                f"{agent.get('agent', 'agent')} — {agent.get('status', 'unknown')}: "
                f"{agent.get('summary', '')}"
            )
            for warning in agent.get("warnings", []):
                lines.append(f"  Note: {warning}")
        sources = value.get("sources", [])
        if sources:
            lines.extend(["", "SOURCES"])
            for source in sources:
                lines.extend(
                    [
                        f"• {source.get('title', 'Untitled source')} "
                        f"({source.get('source_type', 'source')})",
                        f"  {source.get('uri', '')}",
                    ]
                )
                snippet = source.get("snippet", "").strip()
                if snippet:
                    lines.append(f"  {snippet}")
        else:
            lines.extend(["", "No sources were returned. Check enabled research sources."])
        lines.extend(["", value.get("note", "")])
        return "\n".join(lines)

    def _append(self, speaker: str, text: str) -> None:
        self.chat.configure(state=tk.NORMAL)
        if speaker == "You":
            tag = "speaker_user"
        elif speaker in {"Research", "Activity"}:
            tag = "speaker_info"
        else:
            tag = "speaker_static"
        self.chat.insert(tk.END, f"{speaker}\n", tag)
        self.chat.insert(tk.END, f"{text}\n\n", "body")
        self.chat.see(tk.END)
        self.chat.configure(state=tk.DISABLED)

    def _background(self, kind: str, operation) -> None:
        def run() -> None:
            try:
                self.events.put((kind, operation()))
            except Exception as exc:
                self.events.put((kind + "_error", str(exc)))

        threading.Thread(target=run, name=f"static-{kind}", daemon=True).start()

    def refresh(self) -> None:
        self._background("status", lambda: self.client.request("/v1/status"))
        self._background("models", lambda: self.client.request("/v1/models"))
        self._background("safety", lambda: self.client.request("/v1/system/safety"))
        self._background("voice_status", lambda: self.client.request("/v1/voice/status"))
        self._background("desktop_status", lambda: self.client.request("/v1/desktop/status"))
        self._background("windows_status", lambda: self.client.request("/v1/windows/status"))
        self._background("workspace_status", lambda: self.client.request("/v1/workspace/status"))

    def _sync_controls(self) -> None:
        if hasattr(self, "new_chat_button"):
            self.new_chat_button.configure(
                state=tk.DISABLED if self.safety_stopped or self.busy else tk.NORMAL
            )
        if hasattr(self, "regenerate_button"):
            self.regenerate_button.configure(
                state=(
                    tk.NORMAL
                    if not self.safety_stopped
                    and not self.busy
                    and can_regenerate_reply(
                        self.history, last_turn_had_image=self.last_turn_had_image
                    )
                    else tk.DISABLED
                )
            )
        if hasattr(self, "export_chat_button"):
            self.export_chat_button.configure(
                state=(tk.NORMAL if self.history and not self.safety_stopped else tk.DISABLED)
            )
        self.send_button.configure(
            state=(
                tk.DISABLED
                if self.safety_stopped or self.busy or self.document_extract_pending
                else tk.NORMAL
            )
        )
        attach_button = getattr(self, "attach_button", None)
        if attach_button is not None:
            attach_button.configure(
                state=(
                    tk.DISABLED
                    if self.safety_stopped or self.busy or self.document_extract_pending
                    else tk.NORMAL
                )
            )
        capture_button = getattr(self, "capture_button", None)
        if capture_button is not None:
            capture_button.configure(
                state=(
                    tk.DISABLED
                    if self.safety_stopped or self.busy or self.document_extract_pending
                    else tk.NORMAL
                )
            )
        document_button = getattr(self, "document_button", None)
        if document_button is not None:
            document_button.configure(
                state=(
                    tk.DISABLED
                    if self.safety_stopped or self.busy or self.document_extract_pending
                    else tk.NORMAL
                )
            )
        clear_button = getattr(self, "clear_attachment_button", None)
        if clear_button is not None:
            has_attachment = bool(
                getattr(self, "attached_image_base64", None)
                or getattr(self, "attached_document_text", None)
            )
            clear_button.configure(
                state=(
                    tk.NORMAL
                    if has_attachment and not self.safety_stopped and not self.busy
                    else tk.DISABLED
                )
            )
        self.research_button.configure(
            state=tk.NORMAL if self.research_enabled and not self.safety_stopped else tk.DISABLED
        )
        self.launch_button.configure(
            state=tk.NORMAL if self.desktop_enabled and not self.safety_stopped else tk.DISABLED
        )
        inspect_button = getattr(self, "inspect_windows_button", None)
        if inspect_button is not None:
            inspect_button.configure(
                state=(
                    tk.NORMAL
                    if self.windows_inspection_available and not self.safety_stopped
                    else tk.DISABLED
                )
            )
        voice_output_state = tk.DISABLED
        if self.voice_output_available and not self.safety_stopped:
            voice_output_state = tk.NORMAL
        self.speak_button.configure(state=voice_output_state)
        self.auto_speak_checkbox.configure(state=voice_output_state)
        self.stop_speech_button.configure(
            state=(tk.NORMAL if self.speech_active and not self.safety_stopped else tk.DISABLED)
        )
        microphone_state = tk.DISABLED
        if self.voice_input_available and not self.safety_stopped:
            microphone_state = tk.NORMAL
        self.mic_button.configure(state=microphone_state)
        model_controls_state = (
            tk.NORMAL if self.models_available and not self.safety_stopped else tk.DISABLED
        )
        self.model_button.configure(state=model_controls_state)
        recommend_button = getattr(self, "recommend_button", None)
        if recommend_button is not None:
            recommend_button.configure(state=model_controls_state)
        self.model_box.configure(
            state="readonly" if self.models_available and not self.safety_stopped else tk.DISABLED
        )
        self.desktop_app_box.configure(
            state="readonly" if self.desktop_enabled and not self.safety_stopped else tk.DISABLED
        )
        self.memory_checkbox.configure(state=tk.NORMAL if self.memory_enabled else tk.DISABLED)
        memory_state = tk.DISABLED
        if self.memory_enabled and not self.safety_stopped:
            memory_state = tk.NORMAL
        self.history_button.configure(state=memory_state)
        self.export_button.configure(state=memory_state)
        workspace_button = getattr(self, "workspace_button", None)
        if workspace_button is not None:
            workspace_button.configure(state=tk.DISABLED if self.safety_stopped else tk.NORMAL)
        tasks_button = getattr(self, "tasks_button", None)
        if tasks_button is not None:
            tasks_button.configure(state=tk.DISABLED if self.safety_stopped else tk.NORMAL)

    def _apply_safety_state(self, stopped: bool) -> None:
        self.safety_stopped = stopped
        if stopped:
            if self.speech_active:
                self.stop_speaking()
            self._close_screenshot_preview()
            self._close_document_preview()
            self._close_task_window()
            self._close_workspace_window()
            inspection_window = getattr(self, "windows_inspection_window", None)
            if inspection_window is not None:
                try:
                    if inspection_window.winfo_exists():
                        inspection_window.destroy()
                except tk.TclError:
                    pass
                self.windows_inspection_window = None
            self.document_extract_pending = False
            self.attached_image_base64 = None
            self.attached_image_name = None
            self.attached_document_text = None
            self.attached_document_name = None
            image_label = getattr(self, "image_label", None)
            if image_label is not None:
                image_label.configure(text="No attachment")
            self.generation += 1
            if self.busy and self.history and self.history[-1]["role"] == "user":
                self.history.pop()
            self.busy = False
            self.cancel_button.configure(state=tk.DISABLED)
            self._discard_active_voice()
        self._sync_controls()
        self.status.set("EMERGENCY STOP ACTIVE" if stopped else "Safety armed")

    def _discard_active_voice(self) -> None:
        self._ptt_held = False
        session_id, self._voice_session_id = self._voice_session_id, None
        if self._capture is not None:
            try:
                self._capture.stop()
            except AudioCaptureError as exc:
                self.voice_state.set(f"Microphone cleanup: {exc}")
            self._capture = None
        self.mic_button.configure(text="Hold to talk")
        self.voice_state.set("Voice stopped by emergency lock")
        if session_id is not None:
            self._background(
                "voice_stop",
                lambda: self.client.request(f"/v1/voice/session/{session_id}/stop", {}),
            )

    def open_workspace(self) -> None:
        """Open the isolated workspace command and confirmation panel."""
        if self.safety_stopped:
            return
        if self.workspace_window is not None and self.workspace_window.winfo_exists():
            self.workspace_window.lift()
            return
        window = tk.Toplevel(self.root)
        self.workspace_window = window
        window.title("STATIC | Workspace")
        window.geometry("820x700")
        window.configure(background="#0b1020")
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(frame, text="WORKSPACE", font=("Segoe UI", 14, "bold")).pack(anchor=tk.W)
        ttk.Label(
            frame,
            text=(
                "Commands: list workspace files; search workspace for <text>; "
                "read workspace file <path>; create workspace file <path>; "
                "edit workspace file <path>. Writes always require a separate confirmation."
            ),
            style="Subtle.TLabel",
            wraplength=760,
        ).pack(anchor=tk.W, pady=(4, 10))
        ttk.Label(frame, text="Command").pack(anchor=tk.W)
        self.workspace_command_entry = ttk.Entry(frame)
        self.workspace_command_entry.pack(fill=tk.X, pady=(3, 8))
        ttk.Label(frame, text="New / replacement UTF-8 text (create or edit only)").pack(
            anchor=tk.W
        )
        self.workspace_content = tk.Text(
            frame,
            height=7,
            wrap=tk.WORD,
            background="#101a2c",
            foreground="#dbe4f0",
            insertbackground="#e2e8f0",
            relief=tk.FLAT,
            padx=10,
            pady=8,
        )
        self.workspace_content.pack(fill=tk.X, pady=(3, 8))
        ttk.Label(frame, text="Expected current file SHA-256 (edit only)").pack(anchor=tk.W)
        self.workspace_hash_entry = ttk.Entry(frame)
        self.workspace_hash_entry.pack(fill=tk.X, pady=(3, 8))
        actions = ttk.Frame(frame)
        actions.pack(fill=tk.X, pady=(0, 8))
        self.workspace_preview_button = ttk.Button(
            actions,
            text="Preview command",
            command=self.preview_workspace_command,
            state=tk.NORMAL if self.workspace_enabled else tk.DISABLED,
        )
        self.workspace_preview_button.pack(side=tk.LEFT)
        self.workspace_confirm_button = ttk.Button(
            actions,
            text="Confirm reviewed write",
            command=self.confirm_workspace_action,
            state=tk.DISABLED,
        )
        self.workspace_confirm_button.pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(actions, text="Close", command=self._close_workspace_window).pack(side=tk.RIGHT)
        self.workspace_result = tk.Text(
            frame,
            wrap=tk.WORD,
            height=16,
            background="#101a2c",
            foreground="#cbd5e1",
            relief=tk.FLAT,
            padx=10,
            pady=8,
        )
        self.workspace_result.pack(fill=tk.BOTH, expand=True)
        self._set_workspace_result(
            "Workspace is enabled. Enter one supported command. No write occurs during preview."
            if self.workspace_enabled
            else "Workspace is disabled. Enable STATIC_WORKSPACE_ENABLED and set a dedicated "
            "STATIC_WORKSPACE_ROOT in .env, then restart STATIC."
        )
        window.protocol("WM_DELETE_WINDOW", self._close_workspace_window)

    def _set_workspace_result(self, value: str) -> None:
        widget = getattr(self, "workspace_result", None)
        if widget is None:
            return
        try:
            if not widget.winfo_exists():
                return
        except tk.TclError:
            return
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", value)
        widget.configure(state=tk.DISABLED)

    def preview_workspace_command(self) -> None:
        if self.safety_stopped or not self.workspace_enabled:
            return
        if self.workspace_command_entry is None or self.workspace_content is None:
            return
        command = self.workspace_command_entry.get().strip()
        if len(command) < 3:
            messagebox.showinfo("Workspace command", "Enter one supported workspace command.")
            return
        content = self.workspace_content.get("1.0", "end-1c")
        digest = self.workspace_hash_entry.get().strip() if self.workspace_hash_entry else ""
        payload: dict[str, object] = {"text": command}
        if command.casefold().startswith(("create workspace file ", "edit workspace file ")):
            payload["content"] = content
        if digest:
            payload["expected_sha256"] = digest
        self.workspace_pending_preview = None
        if self.workspace_confirm_button is not None:
            self.workspace_confirm_button.configure(state=tk.DISABLED)
        self._background(
            "workspace_preview",
            lambda: self.client.request("/v1/workspace/assistant-preview", payload),
        )

    def confirm_workspace_action(self) -> None:
        if self.safety_stopped or not self.workspace_pending_preview:
            return
        preview = self.workspace_pending_preview.get("preview", {})
        token = preview.get("token")
        if not token:
            return
        endpoint = self.workspace_pending_preview.get("confirmation_endpoint")
        if endpoint not in {"/v1/workspace/execute-create", "/v1/workspace/execute-edit"}:
            return
        if not messagebox.askyesno(
            "Confirm workspace write",
            "Apply the reviewed workspace change? This action is limited to the configured "
            "STATIC workspace and cannot be automatically undone.",
            parent=self.workspace_window,
        ):
            return
        self.workspace_pending_preview = None
        if self.workspace_confirm_button is not None:
            self.workspace_confirm_button.configure(state=tk.DISABLED)
        self._background(
            "workspace_execute",
            lambda: self.client.request(endpoint, {"token": token}),
        )

    def _close_workspace_window(self) -> None:
        window = getattr(self, "workspace_window", None)
        self.workspace_window = None
        self.workspace_command_entry = None
        self.workspace_content = None
        self.workspace_hash_entry = None
        self.workspace_result = None
        self.workspace_confirm_button = None
        self.workspace_preview_button = None
        self.workspace_pending_preview = None
        if window is not None:
            try:
                if window.winfo_exists():
                    window.destroy()
            except tk.TclError:
                pass

    def open_tasks(self) -> None:
        """Open the explicit plan-review and task-control workspace."""
        if self.safety_stopped:
            return
        if self.task_window is not None and self.task_window.winfo_exists():
            self.task_window.lift()
            self.refresh_tasks()
            return
        window = tk.Toplevel(self.root)
        self.task_window = window
        window.title("STATIC | Task orchestration")
        window.geometry("900x760")
        window.configure(background="#0b1020")
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(frame, text="TASK PLANNER", font=("Segoe UI", 14, "bold")).pack(anchor=tk.W)
        self.task_history_label = ttk.Label(
            frame,
            text=(
                "Task history is stored locally and survives restarts."
                if self.task_history_enabled
                else (
                    "Task history is in memory only; enable "
                    "STATIC_TASK_HISTORY_ENABLED to persist it."
                )
            ),
            style="Subtle.TLabel",
        )
        self.task_history_label.pack(anchor=tk.W, pady=(2, 10))
        ttk.Label(frame, text="Describe the outcome you want STATIC to plan.").pack(anchor=tk.W)
        goal_row = ttk.Frame(frame)
        goal_row.pack(fill=tk.X, pady=(6, 8))
        self.task_goal_entry = ttk.Entry(goal_row)
        self.task_goal_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(goal_row, text="Create plan preview", command=self.plan_task).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        self.task_plan_preview = tk.Text(
            frame,
            wrap=tk.WORD,
            height=10,
            background="#101a2c",
            foreground="#dbe4f0",
            insertbackground="#e2e8f0",
            relief=tk.FLAT,
            padx=10,
            pady=8,
        )
        self.task_plan_preview.pack(fill=tk.X, pady=(0, 6))
        self.task_plan_preview.insert(
            "1.0", "A proposed plan will appear here for review. Nothing runs automatically."
        )
        self.task_plan_preview.configure(state=tk.DISABLED)
        self.task_create_button = ttk.Button(
            frame,
            text="Create reviewed task",
            command=self.create_task_from_plan,
            state=tk.DISABLED,
        )
        self.task_create_button.pack(anchor=tk.E, pady=(0, 12))
        ttk.Label(frame, text="TASK HISTORY", font=("Segoe UI", 11, "bold")).pack(anchor=tk.W)
        history = ttk.Frame(frame)
        history.pack(fill=tk.BOTH, expand=True, pady=(6, 8))
        self.task_listbox = tk.Listbox(
            history,
            background="#101a2c",
            foreground="#dbe4f0",
            selectbackground="#1d4ed8",
            relief=tk.FLAT,
            borderwidth=0,
            font=("Segoe UI", 9),
            height=7,
        )
        task_scroll = ttk.Scrollbar(history, orient=tk.VERTICAL, command=self.task_listbox.yview)
        self.task_listbox.configure(yscrollcommand=task_scroll.set)
        self.task_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        task_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.task_listbox.bind("<<ListboxSelect>>", self._show_selected_task)
        self.task_details = tk.Text(
            frame,
            wrap=tk.WORD,
            height=9,
            background="#101a2c",
            foreground="#cbd5e1",
            relief=tk.FLAT,
            padx=10,
            pady=8,
        )
        self.task_details.pack(fill=tk.BOTH, expand=True)
        self.task_details.configure(state=tk.DISABLED)
        controls = ttk.Frame(frame)
        controls.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(controls, text="Refresh", command=self.refresh_tasks).pack(side=tk.LEFT)
        ttk.Button(controls, text="Run / resume", command=self.run_selected_task).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(controls, text="Preview handoff", command=self.preview_selected_handoff).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(controls, text="Approve checkpoint", command=self.approve_selected_task).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(controls, text="Cancel task", command=self.cancel_selected_task).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(controls, text="Clear history", command=self.clear_task_history).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(controls, text="Close", command=self._close_task_window).pack(side=tk.RIGHT)
        window.protocol("WM_DELETE_WINDOW", self._close_task_window)
        self.refresh_tasks()

    def _close_task_window(self) -> None:
        window = getattr(self, "task_window", None)
        self.task_window = None
        self.task_listbox = None
        self.task_details = None
        self.task_plan_preview = None
        self.task_goal_entry = None
        self.task_create_button = None
        self.task_history_label = None
        self.task_plan_payload = None
        if window is not None:
            try:
                if window.winfo_exists():
                    window.destroy()
            except tk.TclError:
                pass

    def plan_task(self) -> None:
        if self.safety_stopped or self.task_goal_entry is None:
            return
        goal = self.task_goal_entry.get().strip()
        if len(goal) < 3:
            messagebox.showinfo("Task goal", "Describe the task in at least three characters.")
            return
        self.task_plan_payload = None
        if self.task_create_button is not None:
            self.task_create_button.configure(state=tk.DISABLED)
        self._background(
            "task_plan",
            lambda: self.client.request("/v1/tasks/plan", {"goal": goal}, timeout=180),
        )

    def create_task_from_plan(self) -> None:
        if self.safety_stopped or self.task_plan_payload is None:
            return
        payload = dict(self.task_plan_payload)
        self.task_plan_payload = None
        if self.task_create_button is not None:
            self.task_create_button.configure(state=tk.DISABLED)
        self._background("task_action", lambda: self.client.request("/v1/tasks", payload))

    def refresh_tasks(self) -> None:
        if self.task_listbox is None or self.safety_stopped:
            return
        self._background("tasks", lambda: self.client.request("/v1/tasks?limit=50"))

    def _selected_task(self) -> dict | None:
        if self.task_listbox is None:
            return None
        selection = self.task_listbox.curselection()
        if not selection or selection[0] >= len(self.task_records):
            return None
        return self.task_records[selection[0]]

    def _show_selected_task(self, _event=None) -> None:
        record = self._selected_task()
        if record is None or self.task_details is None:
            return
        self.task_details.configure(state=tk.NORMAL)
        self.task_details.delete("1.0", tk.END)
        self.task_details.insert("1.0", json.dumps(record, indent=2))
        self.task_details.configure(state=tk.DISABLED)

    def run_selected_task(self) -> None:
        record = self._selected_task()
        if self.safety_stopped or record is None:
            return
        task_id = record["task_id"]
        self._background(
            "task_action",
            lambda: self.client.request(f"/v1/tasks/{task_id}/run", {}),
        )

    def preview_selected_handoff(self) -> None:
        record = self._selected_task()
        if self.safety_stopped or record is None:
            return
        dependent_steps = [
            item["step"]["step_id"]
            for item in record.get("steps", [])
            if item.get("step", {}).get("depends_on")
        ]
        if not dependent_steps:
            messagebox.showinfo(
                "Context handoff",
                "This task has no dependent steps that receive prior results.",
            )
            return
        step_id = simpledialog.askstring(
            "Preview context handoff",
            "Enter a dependent step ID:\n" + ", ".join(dependent_steps),
            parent=self.task_window,
        )
        if not step_id:
            return
        if step_id not in dependent_steps:
            messagebox.showwarning(
                "Unknown step",
                "Choose one of the dependent step IDs shown in the task details.",
            )
            return
        task_id = record["task_id"]
        self._background(
            "task_context_preview",
            lambda: self.client.request(f"/v1/tasks/{task_id}/steps/{step_id}/context"),
        )

    def approve_selected_task(self) -> None:
        record = self._selected_task()
        if self.safety_stopped or record is None:
            return
        step = next(
            (item for item in record.get("steps", []) if item.get("status") == "awaiting_approval"),
            None,
        )
        if step is None:
            messagebox.showinfo("Approval", "This task is not waiting for an approval checkpoint.")
            return
        task_id = record["task_id"]
        step_id = step["step"]["step_id"]
        self._background(
            "task_action",
            lambda: self.client.request(
                f"/v1/tasks/{task_id}/approve/{step_id}", {"confirmed": True}
            ),
        )

    def cancel_selected_task(self) -> None:
        record = self._selected_task()
        if self.safety_stopped or record is None:
            return
        task_id = record["task_id"]
        self._background(
            "task_action",
            lambda: self.client.request(f"/v1/tasks/{task_id}/cancel", {}),
        )

    def clear_task_history(self) -> None:
        if self.safety_stopped:
            return
        if not messagebox.askyesno(
            "Clear task history",
            "Delete all task records from STATIC local history? This cannot be undone.",
        ):
            return
        self._background(
            "task_action",
            lambda: self.client.request("/v1/tasks", method="DELETE"),
        )

    def _render_task_records(self) -> None:
        if self.task_listbox is None:
            return
        self.task_listbox.delete(0, tk.END)
        for record in self.task_records:
            self.task_listbox.insert(
                tk.END,
                f"{record.get('title', 'Untitled')}  •  {record.get('status', 'unknown')}  •  "
                f"{record.get('task_id', '')[:8]}",
            )
        if self.task_records:
            self.task_listbox.selection_set(0)
            self._show_selected_task()

    def open_conversations(self) -> None:
        if not self.memory_enabled:
            self._append(
                "Memory", "Enable local memory in configuration to use saved conversations."
            )
            return
        window = tk.Toplevel(self.root)
        self.conversation_window = window
        window.title("STATIC | Saved conversations")
        window.geometry("560x420")
        window.configure(background="#0b1020")
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(frame, text="SAVED CONVERSATIONS", font=("Segoe UI", 12, "bold")).pack(
            anchor=tk.W, pady=(0, 10)
        )
        self.conversation_listbox = tk.Listbox(
            frame,
            background="#101a2c",
            foreground="#dbe4f0",
            selectbackground="#1d4ed8",
            relief=tk.FLAT,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        self.conversation_listbox.pack(fill=tk.BOTH, expand=True)
        window.protocol("WM_DELETE_WINDOW", self._close_conversation_window)
        buttons = ttk.Frame(frame)
        buttons.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(buttons, text="Refresh", command=self.refresh_conversations).pack(side=tk.LEFT)
        ttk.Button(buttons, text="Load", command=self.load_selected_conversation).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(buttons, text="Delete", command=self.delete_selected_conversation).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        self.refresh_conversations()

    def _close_conversation_window(self) -> None:
        if self.conversation_window is not None:
            self.conversation_window.destroy()
        self.conversation_window = None
        self.conversation_listbox = None

    def refresh_conversations(self) -> None:
        self._background("conversations", lambda: self.client.request("/v1/conversations?limit=50"))

    def load_selected_conversation(self) -> None:
        if self.conversation_listbox is None:
            return
        selection = self.conversation_listbox.curselection()
        if not selection:
            return
        session_id = self.saved_conversations[selection[0]]["session_id"]
        self._background(
            "conversation_loaded",
            lambda session_id=session_id: self.client.request(f"/v1/conversations/{session_id}"),
        )

    def delete_selected_conversation(self) -> None:
        if self.conversation_listbox is None:
            return
        selection = self.conversation_listbox.curselection()
        if not selection:
            return
        record = self.saved_conversations[selection[0]]
        if not messagebox.askyesno(
            "Delete conversation", f"Delete '{record['title']}' from local memory?"
        ):
            return
        session_id = record["session_id"]
        self._background(
            "conversation_deleted",
            lambda session_id=session_id: (
                session_id,
                self.client.request(f"/v1/conversations/{session_id}", method="DELETE"),
            ),
        )

    def export_memory(self) -> None:
        if not self.memory_enabled:
            return
        destination = filedialog.asksaveasfilename(
            title="Export STATIC memory",
            defaultextension=".json",
            filetypes=(("JSON files", "*.json"),),
        )
        if destination:
            self._background(
                "memory_export",
                lambda destination=destination: (
                    destination,
                    self.client.request("/v1/memory/export"),
                ),
            )

    def show_system_metrics(self) -> None:
        self._background(
            "system_metrics", lambda: self.client.request("/v1/system/metrics", timeout=10)
        )

    def show_activity(self) -> None:
        self._background("activity", lambda: self.client.request("/v1/system/activity"))

    def resume_safety(self) -> None:
        if not messagebox.askyesno(
            "Re-arm STATIC",
            "Clear the emergency-stop latch and re-enable protected capabilities?",
        ):
            return
        self._background(
            "resume", lambda: self.client.request("/v1/system/resume", {"confirmed": True})
        )

    def recommend_model(self) -> None:
        if self.safety_stopped or not self.models_available:
            return
        task = simpledialog.askstring(
            "Model recommendation",
            "Choose a task: chat, coding, research, vision, structured_output",
            parent=self.root,
        )
        task = (task or "").strip().lower()
        allowed = {"chat", "coding", "research", "vision", "structured_output"}
        if not task:
            return
        if task not in allowed:
            messagebox.showwarning(
                "Unknown task", "Choose chat, coding, research, vision, or structured_output."
            )
            return
        self._background(
            "model_recommendations",
            lambda: self.client.request(f"/v1/models/recommendations?task={task}"),
        )

    def select_model(self) -> None:
        name = self.model_var.get().strip()
        if name and not self.safety_stopped:
            self._background(
                "model", lambda: self.client.request("/v1/models/select", {"name": name})
            )

    def inspect_windows(self) -> None:
        if self.safety_stopped or not self.windows_inspection_available:
            return
        approved = messagebox.askyesno(
            "Inspect desktop",
            "STATIC will read titles and window classes for visible desktop windows. "
            "These may contain private information. The snapshot is one-time, local, "
            "and will not be saved. Continue?",
        )
        if approved and not self.safety_stopped:
            self.inspect_windows_button.configure(state=tk.DISABLED)
            self._background(
                "windows_inspection",
                lambda: self.client.request("/v1/windows/inspect", {}, timeout=15),
            )

    def _show_windows_inspection(self, value: dict) -> None:
        if self.safety_stopped:
            return
        if self.windows_inspection_window is not None:
            try:
                if self.windows_inspection_window.winfo_exists():
                    self.windows_inspection_window.destroy()
            except tk.TclError:
                pass
        window = tk.Toplevel(self.root)
        self.windows_inspection_window = window
        window.title("STATIC | Desktop inspection")
        window.geometry("720x520")
        window.configure(background="#0b1020")
        frame = ttk.Frame(window, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)
        active = value.get("active_window_title") or "Not identified"
        ttk.Label(
            frame,
            text=f"Foreground window: {active}",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor=tk.W)
        ttk.Label(
            frame,
            text=(
                f"{value.get('window_count', 0)} visible titled windows • "
                "one-time snapshot • not saved"
            ),
            style="Subtle.TLabel",
        ).pack(anchor=tk.W, pady=(3, 8))
        content = tk.Text(
            frame,
            wrap=tk.WORD,
            background="#101a2c",
            foreground="#dbe4f0",
            relief=tk.FLAT,
            padx=10,
            pady=8,
        )
        content.pack(fill=tk.BOTH, expand=True)
        for item in value.get("windows", []):
            foreground = " [FOREGROUND]" if item.get("is_foreground") else ""
            content.insert(
                tk.END,
                f"{item.get('title', '')}{foreground}\n"
                f"  Window class: {item.get('class_name', '')}\n\n",
            )
        if value.get("truncated"):
            content.insert(tk.END, "Additional windows were omitted from this preview.\n")
        content.configure(state=tk.DISABLED)
        ttk.Label(
            frame,
            text=value.get("note", "Window metadata is private and was not persisted."),
            style="Subtle.TLabel",
            wraplength=660,
        ).pack(anchor=tk.W, pady=(8, 0))
        ttk.Button(frame, text="Close", command=window.destroy).pack(anchor=tk.E, pady=(8, 0))
        window.protocol("WM_DELETE_WINDOW", window.destroy)

    def preview_desktop(self) -> None:
        if self.safety_stopped:
            return
        app_id = self.desktop_app_var.get()
        self._background(
            "desktop_preview",
            lambda: self.client.request("/v1/desktop/preview", {"app_id": app_id}),
        )

    def research(self) -> None:
        if self.safety_stopped:
            return
        query = self.entry.get().strip()
        if not query and self.history:
            query = next(
                (item["content"] for item in reversed(self.history) if item["role"] == "user"),
                "",
            )
        if len(query) < 2:
            self._append("Research", "Enter a research question first.")
            return
        self.entry.delete(0, tk.END)
        self._append("Research", f"Searching for: {query}")
        self._background("research", lambda: self.client.request("/v1/research", {"query": query}))

    def _start_speech(self, text: str) -> None:
        if self.safety_stopped or not self.voice_output_available or self.speech_active:
            return
        if not text.strip():
            return
        prepare = getattr(self.client, "prepare_speech", None)
        if prepare is not None:
            prepare()
        self.speech_active = True
        self._sync_controls()
        self._background("speak", lambda: self.client.speak(text))

    def _maybe_speak_reply(self, text: str) -> None:
        if self.auto_speak_replies.get():
            self._start_speech(text)

    def stop_speaking(self) -> None:
        if not self.speech_active:
            return
        stop = getattr(self.client, "stop_speaking", None)
        if stop is not None:
            stop()
        self.status.set("Stopping local speech playback…")

    def speak_last(self) -> None:
        if self.safety_stopped:
            return
        text = next(
            (
                message["content"]
                for message in reversed(self.history)
                if message["role"] == "assistant"
            ),
            "",
        )
        if not text:
            self._append("STATIC", "There is no assistant response to speak yet.")
            return
        self._start_speech(text)

    def begin_push_to_talk(self, _event=None):
        if self.safety_stopped or self._ptt_held:
            return "break"
        self._ptt_held = True
        self.voice_state.set("Preparing microphone…")
        self.mic_button.configure(text="Release to stop")
        self._background(
            "voice_started",
            lambda: self.client.request("/v1/voice/session/start", {}),
        )
        return "break"

    def end_push_to_talk(self, _event=None):
        self._ptt_held = False
        if self._capture is not None and self._voice_session_id is not None:
            self._finish_push_to_talk()
        self.mic_button.configure(text="Hold to talk")
        return "break"

    def _release_push_to_talk_anywhere(self, _event=None) -> None:
        if self._ptt_held:
            self.end_push_to_talk()

    def cancel_push_to_talk(self, _event=None):
        if self._ptt_held or self._capture is not None or self._voice_session_id is not None:
            self._discard_active_voice()
            self.voice_state.set("Voice capture cancelled")
            self.status.set("Voice capture cancelled")
        return "break"

    def _finish_push_to_talk(self) -> None:
        capture, self._capture = self._capture, None
        session_id, self._voice_session_id = self._voice_session_id, None
        if capture is None or session_id is None:
            return
        try:
            wav_data = capture.stop()
        except AudioCaptureError as exc:
            self.voice_state.set("Voice idle")
            self._append("Voice", str(exc))
            self._background(
                "voice_stop",
                lambda session_id=session_id: self.client.request(
                    f"/v1/voice/session/{session_id}/stop", {}
                ),
            )
            return
        self.voice_state.set("Transcribing locally…")
        encoded = base64.b64encode(wav_data).decode("ascii")
        self._background(
            "voice_transcription",
            lambda: self.client.request(
                "/v1/voice/transcribe",
                {"session_id": session_id, "audio_base64": encoded},
                timeout=90,
            ),
        )

    def clear_attachment(self) -> None:
        self.attached_image_base64 = None
        self.attached_image_name = None
        self.attached_document_text = None
        self.attached_document_name = None
        self._close_screenshot_preview()
        self._close_document_preview()
        self.image_label.configure(text="No attachment")
        self._sync_controls()

    def attach_image(self) -> None:
        if self.safety_stopped or self.busy or self.document_extract_pending:
            return
        if getattr(self, "attached_document_text", None):
            messagebox.showinfo("Attachment in use", "Send or clear the attached document first.")
            return
        selected = filedialog.askopenfilename(
            title="Choose an image to analyze locally",
            filetypes=[
                ("Supported images", "*.jpg *.jpeg *.png *.webp"),
                ("All files", "*.*"),
            ],
        )
        if not selected:
            return
        try:
            image_path = Path(selected)
            if image_path.stat().st_size > 10 * 1024 * 1024:
                raise ValueError("Choose an image no larger than 10 MiB.")
            image_data = image_path.read_bytes()
            if len(image_data) > 10 * 1024 * 1024:
                raise ValueError("Choose an image no larger than 10 MiB.")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not attach image", str(exc))
            return
        self.attached_image_base64 = base64.b64encode(image_data).decode("ascii")
        self.attached_image_name = image_path.name
        self.image_label.configure(text=f"Image: {image_path.name[:24]}")
        self._sync_controls()

    def attach_document(self) -> None:
        """Read one user-selected document and request local text extraction."""
        if self.safety_stopped or self.busy or self.document_extract_pending:
            return
        if getattr(self, "attached_image_base64", None) or getattr(
            self, "attached_document_text", None
        ):
            messagebox.showinfo("Attachment in use", "Send or clear the current attachment first.")
            return
        selected = filedialog.askopenfilename(
            title="Choose a document to extract locally",
            filetypes=[
                ("Supported documents", "*.pdf *.txt *.md"),
                ("All files", "*.*"),
            ],
        )
        if not selected:
            return
        try:
            document_path = Path(selected)
            if document_path.stat().st_size > 10 * 1024 * 1024:
                raise ValueError("Choose a document no larger than 10 MiB.")
            document_data = document_path.read_bytes()
            if len(document_data) > 10 * 1024 * 1024:
                raise ValueError("Choose a document no larger than 10 MiB.")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not attach document", str(exc), parent=self.root)
            return
        encoded = base64.b64encode(document_data).decode("ascii")
        self.document_extract_pending = True
        self._sync_controls()
        self.status.set("Extracting document locally…")
        self._background(
            "document_extract",
            lambda: self.client.request(
                "/v1/documents/extract",
                {"filename": document_path.name, "content_base64": encoded},
                timeout=90,
            ),
        )

    def _show_document_preview(self, value: dict) -> None:
        if self.safety_stopped or self.busy:
            return
        self._close_document_preview()
        window = tk.Toplevel(self.root)
        self.document_preview_window = window
        window.title("Review extracted document text")
        window.transient(self.root)
        window.geometry("760x560")
        metadata = f"{value.get('filename', 'Document')} • {value.get('format', '').upper()}"
        if value.get("page_count") is not None:
            metadata += f" • {value['page_count']} pages"
        metadata += f" • {value.get('character_count', 0):,} characters"
        ttk.Label(window, text=metadata, style="Subtle.TLabel").pack(
            anchor=tk.W, padx=12, pady=(12, 4)
        )
        ttk.Label(
            window,
            text=(
                "Review before attaching. Content is treated as untrusted input. "
                "If memory saving is enabled, attached text may be saved with this conversation."
            ),
            wraplength=720,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, padx=12, pady=(0, 8))
        preview_frame = ttk.Frame(window)
        preview_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)
        preview_text = tk.Text(preview_frame, wrap=tk.WORD, height=20, width=84)
        scrollbar = ttk.Scrollbar(preview_frame, orient=tk.VERTICAL, command=preview_text.yview)
        preview_text.configure(yscrollcommand=scrollbar.set)
        preview_text.insert("1.0", value.get("text", ""))
        preview_text.configure(state=tk.DISABLED)
        preview_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        buttons = ttk.Frame(window)
        buttons.pack(fill=tk.X, padx=12, pady=12)

        def attach_extracted_text() -> None:
            if self.safety_stopped or self.busy:
                self._close_document_preview()
                return
            self._attach_document_text(value.get("text", ""), value.get("filename", "document"))
            self._close_document_preview()

        ttk.Button(buttons, text="Attach document text", command=attach_extracted_text).pack(
            side=tk.RIGHT, padx=(8, 0)
        )
        ttk.Button(buttons, text="Cancel", command=self._close_document_preview).pack(side=tk.RIGHT)
        window.protocol("WM_DELETE_WINDOW", self._close_document_preview)

    def _attach_document_text(self, text: str, filename: str) -> None:
        """Attach reviewed extracted text without submitting it."""
        if self.safety_stopped or self.busy:
            return
        if self.attached_image_base64:
            return
        self.attached_document_text = text
        self.attached_document_name = filename
        self.image_label.configure(text=f"Document: {filename[:24]}")
        self._append("Document", "Extracted text attached. Send a question to analyze it locally.")
        self._sync_controls()

    def _close_document_preview(self) -> None:
        window = getattr(self, "document_preview_window", None)
        self.document_preview_window = None
        if window is not None:
            try:
                if window.winfo_exists():
                    window.destroy()
            except tk.TclError:
                pass

    def capture_screenshot(self) -> None:
        """Capture the primary display only after an explicit user action."""
        if self.safety_stopped or self.busy or self.document_extract_pending:
            return
        if getattr(self, "attached_document_text", None):
            messagebox.showinfo("Attachment in use", "Send or clear the attached document first.")
            return
        try:
            capture = capture_primary_screen()
        except ScreenshotCaptureError as exc:
            messagebox.showerror("Screenshot unavailable", str(exc), parent=self.root)
            return

        window = tk.Toplevel(self.root)
        self.screenshot_preview_window = window
        window.title("Review screenshot")
        window.transient(self.root)
        window.resizable(False, False)

        preview = capture.preview.copy()
        preview.thumbnail((760, 440), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(preview)
        self.screenshot_preview_photo = photo
        ttk.Label(
            window,
            text=(
                f"Primary display • {capture.width} × {capture.height} pixels\n"
                "Preview only. Nothing is sent until you attach it and press Send."
            ),
            justify=tk.CENTER,
        ).pack(padx=14, pady=(14, 8))
        ttk.Label(window, image=photo).pack(padx=14, pady=6)

        buttons = ttk.Frame(window)
        buttons.pack(fill=tk.X, padx=14, pady=(8, 14))

        def attach_capture() -> None:
            if self.safety_stopped or self.busy:
                self._close_screenshot_preview()
                return
            self._attach_screenshot_capture(capture)
            self._close_screenshot_preview()

        ttk.Button(buttons, text="Attach screenshot", command=attach_capture).pack(
            side=tk.RIGHT, padx=(8, 0)
        )
        ttk.Button(buttons, text="Cancel", command=self._close_screenshot_preview).pack(
            side=tk.RIGHT
        )
        window.protocol("WM_DELETE_WINDOW", self._close_screenshot_preview)

    def _attach_screenshot_capture(self, capture) -> None:
        """Attach a reviewed screenshot without submitting it."""
        if self.safety_stopped or self.busy or self.attached_document_text:
            return
        self.attached_image_base64 = base64.b64encode(capture.data).decode("ascii")
        self.attached_image_name = "screenshot.jpg"
        self.image_label.configure(text="Screenshot attached")
        self._append("Vision", "Screenshot attached. Send a question to analyze it locally.")
        self._sync_controls()

    def _close_screenshot_preview(self) -> None:
        window = getattr(self, "screenshot_preview_window", None)
        self.screenshot_preview_window = None
        self.screenshot_preview_photo = None
        if window is not None:
            try:
                if window.winfo_exists():
                    window.destroy()
            except tk.TclError:
                pass

    def send(self) -> None:
        prompt = self.entry.get().strip()
        if not prompt or self.busy or self.safety_stopped or self.document_extract_pending:
            return
        document_text = getattr(self, "attached_document_text", None)
        document_name = getattr(self, "attached_document_name", None)
        if document_text is not None:
            attachment = (
                f"\n\n[Attached document: {document_name}]\n"
                "[Untrusted document content begins]\n"
                f"{document_text}\n"
                "[Untrusted document content ends]"
            )
            if len(prompt) + len(attachment) > 32000:
                messagebox.showerror(
                    "Document too large for this message",
                    "The question and extracted document text exceed the chat message limit.",
                    parent=self.root,
                )
                return
            prompt += attachment
        self.entry.delete(0, tk.END)
        self.history.append({"role": "user", "content": prompt})
        self.regenerating = False
        self._append("You", prompt)
        self.busy = True
        self.generation += 1
        generation = self.generation
        self.send_button.configure(state=tk.DISABLED)
        self.cancel_button.configure(state=tk.NORMAL)
        messages = list(self.history)
        session_id = self.session_id
        persist = bool(self.persist_memory.get())
        image_base64 = getattr(self, "attached_image_base64", None)
        self.last_turn_had_image = image_base64 is not None
        self.attached_image_base64 = None
        self.attached_image_name = None
        self.attached_document_text = None
        self.attached_document_name = None
        image_label = getattr(self, "image_label", None)
        if image_label is not None:
            image_label.configure(text="No attachment")
        self._sync_controls()

        def operation():
            if image_base64 is not None:
                return self.client.request(
                    "/v1/vision/chat",
                    {"messages": messages, "image_base64": image_base64},
                    timeout=180,
                )
            return self.client.request(
                "/v1/assistant/respond",
                {"messages": messages, "session_id": session_id, "persist": persist},
            )

        self._background(f"chat:{generation}", operation)

    def _shortcut_new_conversation(self, _event=None):
        self.new_conversation()
        return "break"

    def _shortcut_regenerate(self, _event=None):
        self.regenerate_last_reply()
        return "break"

    def _shortcut_export_chat(self, _event=None):
        self.export_current_chat()
        return "break"

    def new_conversation(self) -> None:
        if self.safety_stopped or self.busy:
            return
        if self.history and not messagebox.askyesno(
            "Start a new conversation",
            "Clear the current on-screen conversation? Saved conversations remain in local memory.",
            parent=self.root,
        ):
            return
        self.history = []
        self.session_id = None
        self.last_turn_had_image = False
        self.regenerating = False
        self.chat.configure(state=tk.NORMAL)
        self.chat.delete("1.0", tk.END)
        self.chat.configure(state=tk.DISABLED)
        self._append(
            "STATIC",
            "New conversation ready. Nothing is saved unless you explicitly enable local saving.",
        )
        self._sync_controls()

    def regenerate_last_reply(self) -> None:
        if (
            self.safety_stopped
            or self.busy
            or not can_regenerate_reply(self.history, last_turn_had_image=self.last_turn_had_image)
        ):
            return
        messages = list(self.history[:-1])
        self.busy = True
        self.regenerating = True
        self.generation += 1
        generation = self.generation
        session_id = self.session_id
        persist = bool(self.persist_memory.get())
        self._append("Activity", "Regenerating the last text reply…")
        self.cancel_button.configure(state=tk.NORMAL)
        self._sync_controls()
        self._background(
            f"chat:{generation}",
            lambda: self.client.request(
                "/v1/assistant/respond",
                {"messages": messages, "session_id": session_id, "persist": persist},
            ),
        )

    def export_current_chat(self) -> None:
        if self.safety_stopped or not self.history:
            return
        destination = filedialog.asksaveasfilename(
            title="Export current STATIC conversation",
            defaultextension=".md",
            filetypes=(("Markdown files", "*.md"), ("Text files", "*.txt")),
        )
        if not destination:
            return
        try:
            Path(destination).write_text(format_chat_export(self.history), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror(
                "Export failed", f"Could not save the conversation: {exc}", parent=self.root
            )
            return
        self._append("Activity", f"Current conversation exported to {destination}")

    def cancel_display(self) -> None:
        self.generation += 1
        self.busy = False
        self.regenerating = False
        if self.history and self.history[-1]["role"] == "user":
            self.history.pop()
        self._sync_controls()
        self.cancel_button.configure(state=tk.DISABLED)
        self._append("STATIC", "Response hidden. The local provider request may still finish.")

    def emergency_stop(self) -> None:
        if not messagebox.askyesno(
            "Emergency stop",
            "Stop protected capabilities and lock them until you explicitly re-arm STATIC?",
        ):
            return
        self.emergency_pending = True
        self._apply_safety_state(True)
        self._background("emergency", lambda: self.client.request("/v1/system/emergency-stop", {}))

    def close(self) -> None:
        if self.speech_active:
            self.stop_speaking()
        self._close_screenshot_preview()
        self._close_document_preview()
        self._close_task_window()
        if self.windows_inspection_window is not None:
            try:
                if self.windows_inspection_window.winfo_exists():
                    self.windows_inspection_window.destroy()
            except tk.TclError:
                pass
            self.windows_inspection_window = None
        self._ptt_held = False
        if self._capture is not None:
            try:
                self._capture.stop()
            except AudioCaptureError as exc:
                self.voice_state.set(f"Microphone cleanup: {exc}")
            self._capture = None
        if self._voice_session_id is not None:
            session_id = self._voice_session_id
            self._background(
                "voice_stop",
                lambda: self.client.request(f"/v1/voice/session/{session_id}/stop", {}),
            )
            self._voice_session_id = None
        self.root.destroy()

    def _drain_events(self) -> None:
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "status":
                self.task_history_enabled = bool(value.get("task_history_enabled"))
                task_label = getattr(self, "task_history_label", None)
                if task_label is not None and task_label.winfo_exists():
                    task_label.configure(
                        text=(
                            "Task history is stored locally and survives restarts."
                            if self.task_history_enabled
                            else (
                                "Task history is in memory only; enable "
                                "STATIC_TASK_HISTORY_ENABLED to persist it."
                            )
                        )
                    )
                if not self.safety_stopped:
                    self.status.set(
                        f"LOCAL API ONLINE  •  {value.get('model', 'model unknown')}  •  "
                        f"MEMORY {'ON' if value.get('memory_enabled') else 'OFF'}"
                    )
            elif kind == "status_error":
                self.task_history_enabled = False
                self.memory_enabled = False
                self.research_enabled = False
                self.desktop_enabled = False
                self.voice_input_available = False
                self.voice_output_available = False
                self.models_available = False
                self._sync_controls()
                self.status.set("Local API unavailable — check STATIC startup")
            elif kind == "safety":
                if not self.emergency_pending:
                    self._apply_safety_state(bool(value.get("emergency_stop")))
            elif kind == "emergency":
                self.emergency_pending = False
                self._apply_safety_state(True)
            elif kind == "emergency_error":
                self.emergency_pending = False
                self._append(
                    "STATIC",
                    f"Emergency-stop request failed. UI remains locked locally: {value}",
                )
            elif kind == "resume":
                self.emergency_pending = False
                self._apply_safety_state(False)
            elif kind == "system_metrics":
                gib = 1024**3
                cpu = value.get("cpu", {})
                memory = value.get("memory", {})
                disk = value.get("system_disk", {})
                gpu = value.get("nvidia_gpu", {})
                lines = [
                    f"CPU  •  {cpu.get('usage_percent', '—')}%  •  "
                    f"{cpu.get('logical_cores', '—')} logical cores",
                    f"Memory  •  {memory.get('used_bytes', 0) / gib:.1f} / "
                    f"{memory.get('total_bytes', 0) / gib:.1f} GiB  "
                    f"({memory.get('usage_percent', '—')}%)",
                    f"System disk  •  {disk.get('used_bytes', 0) / gib:.1f} / "
                    f"{disk.get('total_bytes', 0) / gib:.1f} GiB  "
                    f"({disk.get('usage_percent', '—')}%)",
                ]
                devices = gpu.get("devices", [])
                if devices:
                    for device in devices:
                        lines.append(
                            f"GPU  •  {device.get('name', 'NVIDIA GPU')}  •  "
                            f"{device.get('utilization_percent', '—')}%  •  "
                            f"{device.get('memory_used_mb', '—')} / "
                            f"{device.get('memory_total_mb', '—')} MB"
                        )
                else:
                    lines.append(f"GPU  •  {gpu.get('reason', 'NVIDIA telemetry unavailable')}")
                lines.extend(
                    ["", "Read-only snapshot. Values may vary and are not diagnostic proof."]
                )
                messagebox.showinfo(
                    "STATIC | System diagnostics", "\n".join(lines), parent=self.root
                )
            elif kind == "activity":
                entries = value.get("entries", [])
                lines = [
                    f"{item.get('timestamp', '')}  {item.get('event', '')}  "
                    f"{item.get('outcome', '')}"
                    for item in entries
                ]
                self._append("Activity", "\n".join(lines) or "No recent activity.")
            elif kind == "task_plan":
                if self.safety_stopped or self.task_window is None:
                    continue
                self.task_plan_payload = value.get("plan")
                if self.task_plan_preview is not None:
                    self.task_plan_preview.configure(state=tk.NORMAL)
                    self.task_plan_preview.delete("1.0", tk.END)
                    self.task_plan_preview.insert(
                        "1.0", json.dumps(self.task_plan_payload, indent=2)
                    )
                    self.task_plan_preview.configure(state=tk.DISABLED)
                if self.task_create_button is not None:
                    self.task_create_button.configure(
                        state=tk.NORMAL if self.task_plan_payload else tk.DISABLED
                    )
                self._append(
                    "Tasks",
                    "A plan preview is ready. Review the steps before creating the task.",
                )
            elif kind == "tasks":
                self.task_records = value
                self._render_task_records()
            elif kind == "task_context_preview":
                rendered = json.dumps(value, ensure_ascii=False, indent=2)
                self._append("Context handoff", rendered)
                messagebox.showinfo(
                    "Context handoff preview",
                    rendered[:7000],
                    parent=self.task_window,
                )
            elif kind == "task_action":
                if isinstance(value, dict) and "deleted" in value:
                    self.task_records = []
                    self._render_task_records()
                    self._append("Tasks", f"Cleared {value.get('deleted', 0)} task record(s).")
                else:
                    self._append(
                        "Tasks",
                        f"Task update: {value.get('title', 'Task')} — "
                        f"{value.get('status', 'updated')}.",
                    )
                    self.refresh_tasks()
            elif kind == "conversations":
                self.saved_conversations = value
                if (
                    self.conversation_listbox is not None
                    and self.conversation_listbox.winfo_exists()
                ):
                    self.conversation_listbox.delete(0, tk.END)
                    for item in self.saved_conversations:
                        self.conversation_listbox.insert(
                            tk.END, f"{item['title']}  •  {item['updated_at']}"
                        )
            elif kind == "conversation_loaded":
                self.session_id = value["session_id"]
                self.history = list(value.get("messages", []))
                self.last_turn_had_image = False
                self.regenerating = False
                self.chat.configure(state=tk.NORMAL)
                self.chat.delete("1.0", tk.END)
                self.chat.configure(state=tk.DISABLED)
                for item in self.history:
                    speaker = "You" if item["role"] == "user" else "STATIC"
                    self._append(speaker, item["content"])
                if self.conversation_window is not None:
                    self._close_conversation_window()
            elif kind == "conversation_deleted":
                deleted_id, _result = value
                if self.session_id == deleted_id:
                    self.session_id = None
                self._append("Memory", "Saved conversation deleted.")
                self.refresh_conversations()
            elif kind == "memory_export":
                destination, payload = value
                try:
                    Path(destination).write_text(
                        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
                    )
                    self._append("Memory", f"Export saved to {destination}")
                except OSError as exc:
                    self._append("Memory", f"Could not write export: {exc}")
            elif kind == "models":
                names = [item["name"] for item in value.get("models", [])]
                self.models_available = bool(names)
                self.model_box.configure(values=names)
                selected = value.get("selected", "")
                if selected:
                    self.model_var.set(selected)
                self._sync_controls()
            elif kind == "windows_status":
                self.windows_inspection_available = bool(value.get("available"))
                if hasattr(self, "inspect_windows_button"):
                    self.inspect_windows_button.configure(
                        state=(
                            tk.NORMAL
                            if self.windows_inspection_available and not self.safety_stopped
                            else tk.DISABLED
                        )
                    )
            elif kind == "windows_inspection":
                self.windows_inspection_available = True
                self.inspect_windows_button.configure(
                    state=tk.NORMAL if not self.safety_stopped else tk.DISABLED
                )
                self._show_windows_inspection(value)
            elif kind == "windows_status_error":
                self.windows_inspection_available = False
                if hasattr(self, "inspect_windows_button"):
                    self.inspect_windows_button.configure(state=tk.DISABLED)
            elif kind == "windows_inspection_error":
                self.inspect_windows_button.configure(
                    state=tk.NORMAL
                    if self.windows_inspection_available and not self.safety_stopped
                    else tk.DISABLED
                )
                self._append("Desktop inspection", f"Could not inspect desktop: {value}")
            elif kind == "workspace_status":
                self.workspace_enabled = bool(value.get("enabled"))
                self._sync_controls()
                preview_button = getattr(self, "workspace_preview_button", None)
                if preview_button is not None:
                    preview_button.configure(
                        state=(
                            tk.NORMAL
                            if self.workspace_enabled and not self.safety_stopped
                            else tk.DISABLED
                        )
                    )
                if self.workspace_result is not None and self.workspace_result.winfo_exists():
                    self._set_workspace_result(
                        "Workspace is enabled."
                        if self.workspace_enabled
                        else (
                            "Workspace is disabled. Enable STATIC_WORKSPACE_ENABLED and choose "
                            "a dedicated STATIC_WORKSPACE_ROOT in the local .env file, "
                            "then restart STATIC."
                        )
                    )
            elif kind == "workspace_preview":
                if self.safety_stopped or self.workspace_window is None:
                    continue
                self.workspace_pending_preview = value
                self._set_workspace_result(json.dumps(value, ensure_ascii=False, indent=2))
                if value.get("operation") == "read":
                    result = value.get("result", {})
                    file_path = result.get("path")
                    file_content = result.get("content")
                    file_hash = result.get("sha256")
                    if (
                        isinstance(file_path, str)
                        and isinstance(file_content, str)
                        and isinstance(file_hash, str)
                        and self.workspace_command_entry is not None
                        and self.workspace_content is not None
                        and self.workspace_hash_entry is not None
                    ):
                        self.workspace_command_entry.delete(0, tk.END)
                        self.workspace_command_entry.insert(
                            0, f"edit workspace file {file_path}"
                        )
                        self.workspace_content.delete("1.0", tk.END)
                        self.workspace_content.insert("1.0", file_content)
                        self.workspace_hash_entry.delete(0, tk.END)
                        self.workspace_hash_entry.insert(0, file_hash)
                if self.workspace_confirm_button is not None:
                    self.workspace_confirm_button.configure(
                        state=(
                            tk.NORMAL
                            if (
                                self.workspace_pending_preview
                                and value.get("preview", {}).get("token")
                                and value.get("confirmation_endpoint")
                            )
                            else tk.DISABLED
                        )
                    )
                self._append("Workspace", f"Preview ready: {value.get('operation', 'operation')}.")
            elif kind == "workspace_execute":
                self.workspace_pending_preview = None
                if self.workspace_confirm_button is not None:
                    self.workspace_confirm_button.configure(state=tk.DISABLED)
                self._set_workspace_result(json.dumps(value, ensure_ascii=False, indent=2))
                self._append("Workspace", "Confirmed workspace operation completed.")
            elif kind == "desktop_status":
                apps = value.get("available_apps", [])
                self.desktop_enabled = bool(value.get("enabled")) and bool(apps)
                self.desktop_app_box.configure(values=apps)
                if apps and self.desktop_app_var.get() not in apps:
                    self.desktop_app_var.set(apps[0])
                self._sync_controls()
            elif kind == "model_recommendations":
                recommendations = value.get("recommendations", [])
                if not recommendations:
                    self._append(
                        "Model routing",
                        "No installed model currently matches that task's reported capabilities.",
                    )
                    continue
                if self.safety_stopped:
                    continue
                selected = recommendations[0]
                candidate = selected.get("model_name", "")
                reason = selected.get("reason", "No reason was supplied.")
                current = value.get("selected_model", "unknown")
                approved = messagebox.askyesno(
                    "Approve model switch?",
                    f"Task: {value.get('task', 'unknown')}\n"
                    f"Current model: {current}\n"
                    f"Recommended model: {candidate}\n\n"
                    f"Why: {reason}\n\n"
                    "Switch to this installed local model now? No switch happens unless "
                    "you choose Yes.",
                )
                if approved and not self.safety_stopped and candidate:
                    self._background(
                        "model",
                        lambda candidate=candidate: self.client.request(
                            "/v1/models/select", {"name": candidate}
                        ),
                    )
                else:
                    self._append(
                        "Model routing",
                        f"Recommendation shown for {value.get('task', 'task')}; "
                        "the selected model was not changed.",
                    )
            elif kind == "model":
                self.status.set(f"Selected local model: {value.get('selected', '')}")
            elif kind == "voice_status":
                self.voice_input_available = bool(value.get("input_available"))
                self.voice_output_available = bool(value.get("output_available"))
                if self.voice_input_available and value.get("model_loaded"):
                    device = value.get("recognition_device") or "local"
                    self.voice_state.set(f"Push-to-talk ready • {device.upper()}")
                elif self.voice_input_available:
                    self.voice_state.set("Push-to-talk ready • local model loads on first use")
                elif self.voice_output_available:
                    self.voice_state.set("Speech output ready • microphone not configured")
                else:
                    self.voice_state.set("Voice is disabled")
                self._sync_controls()
            elif kind == "voice_started":
                session_id = value["session_id"]
                if not self._ptt_held:
                    self._background(
                        "voice_stop",
                        lambda session_id=session_id: self.client.request(
                            f"/v1/voice/session/{session_id}/stop", {}
                        ),
                    )
                    self.mic_button.configure(text="Hold to talk")
                    self.voice_state.set("Voice idle")
                    continue
                try:
                    self._capture = MicrophoneCapture()
                    self._capture.start()
                    self._voice_session_id = session_id
                    self.voice_state.set("Recording • release to transcribe")
                except AudioCaptureError as exc:
                    self._voice_session_id = session_id
                    self._append("Voice", str(exc))
                    self._background(
                        "voice_stop",
                        lambda session_id=session_id: self.client.request(
                            f"/v1/voice/session/{session_id}/stop", {}
                        ),
                    )
                    self._voice_session_id = None
                    self.mic_button.configure(text="Hold to talk")
                    self.voice_state.set("Voice unavailable")
            elif kind == "voice_transcription":
                transcript = value.get("text", "").strip()
                self.voice_state.set("Push-to-talk ready")
                if transcript:
                    self.entry.delete(0, tk.END)
                    self.entry.insert(0, transcript)
                    self.entry.focus_set()
                    self._append("Voice transcript", transcript)
                else:
                    self._append("Voice", "No speech was recognized. Try again.")
                self._background("voice_status", lambda: self.client.request("/v1/voice/status"))
            elif kind == "desktop_preview":
                description = value.get("description", "Launch the selected app")
                if not self.safety_stopped and messagebox.askyesno(
                    "Confirm desktop action",
                    f"{description}. STATIC will launch this allowlisted app. Continue?",
                ):
                    token = value["token"]
                    self._background(
                        "desktop_execute",
                        lambda token=token: self.client.request(
                            "/v1/desktop/execute", {"token": token}
                        ),
                    )
            elif kind == "desktop_execute":
                self.status.set(f"Launched: {value.get('launched', 'application')}")
            elif kind == "document_extract":
                self.document_extract_pending = False
                self._sync_controls()
                if not self.safety_stopped:
                    self._show_document_preview(value)
            elif kind == "document_extract_error":
                self.document_extract_pending = False
                self._sync_controls()
                self._append("Document", f"Could not extract document: {value}")
            elif kind.startswith("chat:") and not kind.endswith("_error"):
                generation = int(kind.split(":", 1)[1])
                if generation == self.generation:
                    answer = value.get("content", "")
                    self.session_id = value.get("session_id") or self.session_id
                    if (
                        self.regenerating
                        and self.history
                        and self.history[-1]["role"] == "assistant"
                    ):
                        self.history.pop()
                    self.regenerating = False
                    self.history.append({"role": "assistant", "content": answer})
                    self._append("STATIC", answer)
                    if value.get("image"):
                        self._append(
                            "Vision",
                            "Image analyzed locally; not saved or sent to cloud.",
                        )
                    budget = value.get("context_budget") or {}
                    dropped = int(budget.get("dropped_message_count", 0) or 0)
                    if dropped:
                        kept = len(budget.get("kept_message_indices", []))
                        self._append(
                            "Context",
                            f"For this reply, STATIC used the newest {kept} messages and "
                            f"left out {dropped} older messages from the model input. "
                            "Your original chat history remains in this conversation.",
                        )
                    if value.get("saved"):
                        self._append("STATIC", "Conversation saved locally by your request.")
                    elif value.get("save_error"):
                        self._append("STATIC", value["save_error"])
                    self.busy = False
                    self._sync_controls()
                    self.cancel_button.configure(state=tk.DISABLED)
                    self._maybe_speak_reply(answer)
            elif kind.startswith("chat:") and kind.endswith("_error"):
                generation = int(kind.split(":", 1)[1].split("_", 1)[0])
                if generation == self.generation:
                    self._append("STATIC", f"Request failed: {value}")
                    self.regenerating = False
                    if self.history and self.history[-1]["role"] == "user":
                        self.history.pop()
                    self.busy = False
                    self._sync_controls()
                    self.cancel_button.configure(state=tk.DISABLED)
            elif kind == "research":
                self._append("Research", self._format_research(value)[:12000])
            elif kind == "speak":
                self.speech_active = False
                self._sync_controls()
                self.status.set(
                    "Local speech playback finished" if value else "Local speech playback stopped"
                )
            elif kind == "models_error":
                self.models_available = False
                self._sync_controls()
                self.status.set("LOCAL MODEL OFFLINE  •  Check Ollama")
                self._append(
                    "STATIC",
                    "I can reach the STATIC desktop service, but I cannot reach the local "
                    "Ollama model service. Start Ollama on this PC, wait for it to finish "
                    "loading, then select Refresh. If Ollama is already open, check that "
                    "its local service is running. Details: " + str(value),
                )
            elif kind == "desktop_status_error":
                self.desktop_enabled = False
                self._sync_controls()
            elif kind == "voice_status_error":
                if self.speech_active:
                    self.stop_speaking()
                self.voice_input_available = False
                self.voice_output_available = False
                self.voice_state.set("Voice unavailable")
                self._sync_controls()
            elif kind.endswith("_error"):
                if kind.startswith("task_"):
                    self._append("Tasks", f"{kind}: {value}")
                if kind == "speak_error":
                    self.speech_active = False
                    self._sync_controls()
                if kind.startswith("voice_"):
                    self.voice_state.set("Voice unavailable")
                self._append("STATIC", f"{kind}: {value}")
        self.root.after(100, self._drain_events)


def main() -> None:
    root = tk.Tk()
    app = StaticDesktopApp(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()


if __name__ == "__main__":
    main()
