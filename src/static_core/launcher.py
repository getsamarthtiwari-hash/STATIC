"""Single-process desktop launcher for the local STATIC API and Tk interface."""

from __future__ import annotations

import secrets
import threading
import time
import tkinter as tk
from tkinter import messagebox
from urllib.error import URLError
from urllib.request import urlopen

import uvicorn

from static_core.api import app, settings
from static_core.ui import StaticClient, StaticDesktopApp


def _wait_until_ready(server: uvicorn.Server, base_url: str, timeout_seconds: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline and not server.should_exit:
        try:
            if not server.started:
                time.sleep(0.1)
                continue
            with urlopen(f"{base_url}/health", timeout=0.5) as response:
                if response.status == 200:
                    return True
        except (URLError, TimeoutError, OSError):
            time.sleep(0.15)
    return False


def _create_server() -> uvicorn.Server:
    """Create the API server without console-dependent default logging.

    PyInstaller's --windowed build has no stdout/stderr streams. Uvicorn's
    default formatter probes stderr.isatty(), which raises when stderr is None.
    STATIC presents errors in its desktop UI, so it does not need Uvicorn's
    console logging configuration.
    """
    return uvicorn.Server(
        uvicorn.Config(
            app,
            host=settings.host,
            port=settings.port,
            log_level="warning",
            access_log=False,
            log_config=None,
        )
    )


def main() -> None:
    """Start the loopback API, wait for readiness, then open the desktop UI."""
    # The UI and API share a per-process secret; no reusable token is written to disk.
    api_token = secrets.token_urlsafe(32)
    app.state.api_token = api_token
    server = _create_server()
    api_thread = threading.Thread(target=server.run, name="static-api", daemon=True)
    api_thread.start()
    try:
        url_host = f"[{settings.host}]" if ":" in settings.host else settings.host
        base_url = f"http://{url_host}:{settings.port}"
        if not _wait_until_ready(server, base_url):
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "STATIC could not start",
                "The local API did not become ready. Check whether the configured port "
                "is already in use, then restart STATIC.",
            )
            root.destroy()
            return
        root = tk.Tk()
        desktop = StaticDesktopApp(root, client=StaticClient(base_url, api_token=api_token))
        root.protocol("WM_DELETE_WINDOW", desktop.close)
        root.mainloop()
    finally:
        server.should_exit = True
        api_thread.join(timeout=5)


if __name__ == "__main__":
    main()
