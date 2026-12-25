"""Small local JARVIS-style desktop console using the Python standard library.

Run with: python -m static_core.ui
The UI talks only to STATIC's loopback HTTP API and never runs model-generated commands.
"""

from __future__ import annotations

import json
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from urllib.error import URLError
from urllib.request import Request, urlopen


class StaticClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8765") -> None:
        self.base_url = base_url.rstrip("/")

    def request(self, path: str, payload: dict | None = None, *, timeout: float = 65) -> object:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"},
            method="GET" if payload is None else "POST",
        )
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def speak(self, text: str) -> bool:
        request = Request(
            self.base_url + "/v1/voice/speak",
            data=json.dumps({"text": text}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=30) as response:
            audio = response.read()
        import winsound

        winsound.PlaySound(audio, winsound.SND_MEMORY)
        return True


class StaticDesktopApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("STATIC — Local Assistant")
        self.root.geometry("920x680")
        self.client = StaticClient()
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.history: list[dict[str, str]] = []
        self.session_id: str | None = None
        self.persist_memory = tk.BooleanVar(value=False)
        self.generation = 0
        self.busy = False
        self._build()
        self.root.after(100, self._drain_events)
        self._background("status", lambda: self.client.request("/v1/status"))

    def _build(self) -> None:
        shell = ttk.Frame(self.root, padding=12)
        shell.pack(fill=tk.BOTH, expand=True)
        header = ttk.Frame(shell)
        header.pack(fill=tk.X)
        ttk.Label(header, text="STATIC", font=("Segoe UI", 20, "bold")).pack(side=tk.LEFT)
        self.status = tk.StringVar(value="Connecting to local STATIC API…")
        ttk.Label(header, textvariable=self.status).pack(side=tk.RIGHT)
        self.chat = tk.Text(shell, wrap=tk.WORD, state=tk.DISABLED, font=("Segoe UI", 10))
        self.chat.pack(fill=tk.BOTH, expand=True, pady=(12, 8))
        controls = ttk.Frame(shell)
        controls.pack(fill=tk.X)
        self.entry = ttk.Entry(controls)
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.entry.bind("<Return>", lambda _event: self.send())
        self.send_button = ttk.Button(controls, text="Send", command=self.send)
        self.send_button.pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(
            controls, text="Research", command=self.research
        ).pack(side=tk.LEFT, padx=(8, 0))
        self.cancel_button = ttk.Button(
            controls, text="Cancel response", command=self.cancel_display, state=tk.DISABLED
        )
        self.cancel_button.pack(side=tk.LEFT, padx=(8, 0))
        footer = ttk.Frame(shell)
        footer.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(footer, text="Refresh status", command=self.refresh).pack(side=tk.LEFT)
        ttk.Button(
            footer, text="Speak last", command=self.speak_last
        ).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(footer, text="Emergency stop", command=self.emergency_stop).pack(side=tk.RIGHT)
        ttk.Checkbutton(
            footer, text="Save conversation locally", variable=self.persist_memory
        ).pack(side=tk.LEFT, padx=(12, 0))
        ttk.Label(
            shell,
            text=(
                "Local API • Model output is text only • "
                "Desktop actions require separate confirmation"
            ),
        ).pack(anchor=tk.W, pady=(8, 0))

    def _append(self, speaker: str, text: str) -> None:
        self.chat.configure(state=tk.NORMAL)
        self.chat.insert(tk.END, f"{speaker}: {text}\n\n")
        self.chat.see(tk.END)
        self.chat.configure(state=tk.DISABLED)

    def _background(self, kind: str, operation) -> None:
        def run() -> None:
            try:
                self.events.put((kind, operation()))
            except (URLError, TimeoutError, ValueError, OSError, ImportError, RuntimeError) as exc:
                self.events.put((kind + "_error", str(exc)))

        threading.Thread(target=run, daemon=True).start()

    def refresh(self) -> None:
        self._background("status", lambda: self.client.request("/v1/status"))

    def research(self) -> None:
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
        self._append("Research query", query)
        self._background(
            "research", lambda: self.client.request("/v1/research", {"query": query})
        )

    def speak_last(self) -> None:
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
        self._background("speak", lambda: self.client.speak(text))

    def send(self) -> None:
        prompt = self.entry.get().strip()
        if not prompt or self.busy:
            return
        self.entry.delete(0, tk.END)
        self.history.append({"role": "user", "content": prompt})
        self._append("You", prompt)
        self.busy = True
        self.generation += 1
        generation = self.generation
        self.send_button.configure(state=tk.DISABLED)
        self.cancel_button.configure(state=tk.NORMAL)
        messages = list(self.history)
        self._background(
            f"chat:{generation}",
            lambda: self.client.request(
                "/v1/assistant/respond",
                {
                    "messages": messages,
                    "session_id": self.session_id,
                    "persist": self.persist_memory.get(),
                },
            ),
        )

    def cancel_display(self) -> None:
        # This invalidates the UI result; it does not claim to stop provider inference.
        self.generation += 1
        self.busy = False
        if self.history and self.history[-1]["role"] == "user":
            self.history.pop()
        self.send_button.configure(state=tk.NORMAL)
        self.cancel_button.configure(state=tk.DISABLED)
        self._append("STATIC", "Response hidden. The local provider request may still finish.")

    def emergency_stop(self) -> None:
        if not messagebox.askyesno(
            "Emergency stop", "Stop permission-gated desktop actions and lock them until re-armed?"
        ):
            return
        self._background(
            "emergency",
            lambda: self.client.request("/v1/system/emergency-stop", {}),
        )

    def _drain_events(self) -> None:
        while not self.events.empty():
            kind, value = self.events.get()
            if kind == "status":
                self.status.set(
                    f"API online • model: {value.get('model', 'unknown')} • "
                    f"memory: {'on' if value.get('memory_enabled') else 'off'}"
                )
            elif kind == "status_error":
                self.status.set("API unavailable — start STATIC first")
            elif kind.startswith("chat:") and not kind.endswith("_error"):
                generation = int(kind.split(":", 1)[1])
                if generation == self.generation:
                    answer = value.get("content", "")
                    self.session_id = value.get("session_id") or self.session_id
                    self.history.append({"role": "assistant", "content": answer})
                    self._append("STATIC", answer)
                    if value.get("saved"):
                        self._append("STATIC", "Conversation saved locally by your request.")
                    self.busy = False
                    self.send_button.configure(state=tk.NORMAL)
                    self.cancel_button.configure(state=tk.DISABLED)
            elif kind.startswith("chat:") and kind.endswith("_error"):
                generation = int(kind.split(":", 1)[1].split("_", 1)[0])
                if generation == self.generation:
                    self._append("STATIC", f"Request failed: {value}")
                    if self.history and self.history[-1]["role"] == "user":
                        self.history.pop()
                    self.busy = False
                    self.send_button.configure(state=tk.NORMAL)
                    self.cancel_button.configure(state=tk.DISABLED)
            elif kind == "research":
                self._append("Research results", json.dumps(value, ensure_ascii=False)[:12000])
            elif kind == "speak":
                self.status.set("Local speech playback finished")
            elif kind == "emergency":
                self.status.set("Emergency stop active")
            elif kind.endswith("_error"):
                self._append("STATIC", f"{kind}: {value}")
        self.root.after(100, self._drain_events)


def main() -> None:
    root = tk.Tk()
    StaticDesktopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
