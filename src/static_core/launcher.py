"""Single-process desktop launcher for the local STATIC API and Tk interface."""

from __future__ import annotations

import threading
import time
from urllib.error import URLError
from urllib.request import urlopen

import tkinter as tk
import uvicorn

from static_core.api import app
from static_core.ui import StaticDesktopApp


def _wait_until_ready(server: uvicorn.Server, timeout_seconds: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline and not server.should_exit:
        try:
            if not server.started:
                time.sleep(0.1)
                continue
            with urlopen("http://127.0.0.1:8765/health", timeout=0.5) as response:
                if response.status == 200:
                    return True
        except (URLError, TimeoutError, OSError):
            time.sleep(0.15)
    return False


def main() -> None:
    """Start the loopback API, wait for readiness, then open the desktop UI."""
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=8765,
            log_level="warning",
            access_log=False,
        )
    )
    api_thread = threading.Thread(target=server.run, name="static-api", daemon=True)
    api_thread.start()
    try:
        if not _wait_until_ready(server):
            raise RuntimeError(
                "STATIC's local API did not become ready. Check whether port 8765 is already in use."
            )
        root = tk.Tk()
        desktop = StaticDesktopApp(root)
        root.protocol("WM_DELETE_WINDOW", desktop.close)
        root.mainloop()
    finally:
        server.should_exit = True
        api_thread.join(timeout=5)


if __name__ == "__main__":
    main()
