"""Explicit, read-only inspection of visible Windows desktop windows."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from typing import Any

MAX_WINDOWS = 30
MAX_TITLE_LENGTH = 160
MAX_CLASS_LENGTH = 80


class WindowsIntelligenceError(RuntimeError):
    """A safe Windows-inspection failure."""


class WindowsIntelligence:
    """Read visible window metadata only after an explicit user request."""

    def __init__(self, *, enabled: bool = False) -> None:
        self.enabled = enabled

    def status(self) -> dict[str, object]:
        supported = sys.platform == "win32"
        return {
            "enabled": self.enabled,
            "supported": supported,
            "available": self.enabled and supported,
            "mode": "read_only",
            "automatic_monitoring": False,
            "persistence": False,
        }

    def inspect(self) -> dict[str, Any]:
        if not self.enabled:
            raise WindowsIntelligenceError("Windows intelligence is disabled.")
        if sys.platform != "win32":
            raise WindowsIntelligenceError("Windows intelligence is available only on Windows.")
        try:
            windows, foreground = _enumerate_windows()
        except (OSError, AttributeError, ctypes.ArgumentError) as exc:
            raise WindowsIntelligenceError(
                "Windows could not provide desktop window metadata."
            ) from exc
        visible = [
            {
                "title": title[:MAX_TITLE_LENGTH],
                "class_name": class_name[:MAX_CLASS_LENGTH],
                "is_foreground": handle == foreground,
            }
            for handle, title, class_name in windows
            if title.strip()
        ]
        visible = visible[:MAX_WINDOWS]
        active = next((item["title"] for item in visible if item["is_foreground"]), None)
        return {
            "active_window_title": active,
            "windows": visible,
            "window_count": len(visible),
            "truncated": len(windows) > MAX_WINDOWS,
            "read_only": True,
            "persisted": False,
            "automatic_monitoring": False,
            "note": (
                "Visible window titles can contain private information. "
                "This one-time inspection was requested by the user and was not saved."
            ),
        }


def _enumerate_windows() -> tuple[list[tuple[int, str, str]], int]:
    """Return visible top-level window handles, titles, classes, and foreground handle."""
    if sys.platform != "win32":
        raise OSError("Windows APIs are unavailable.")
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
    user32.GetForegroundWindow.restype = wintypes.HWND
    found: list[tuple[int, str, str]] = []

    def collect(hwnd: int, _lparam: int) -> bool:
        if len(found) >= MAX_WINDOWS + 1:
            return True
        if not user32.IsWindowVisible(hwnd):
            return True
        length = min(int(user32.GetWindowTextLengthW(hwnd)), MAX_TITLE_LENGTH)
        if length <= 0:
            return True
        title_buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title_buffer, length + 1)
        class_buffer = ctypes.create_unicode_buffer(MAX_CLASS_LENGTH + 1)
        user32.GetClassNameW(hwnd, class_buffer, MAX_CLASS_LENGTH + 1)
        title = title_buffer.value.strip()
        if title:
            found.append((int(hwnd), title, class_buffer.value))
        return True

    callback = callback_type(collect)
    if not user32.EnumWindows(callback, 0):
        error = ctypes.get_last_error()
        raise OSError(error, "EnumWindows failed")
    foreground = user32.GetForegroundWindow()
    return found, int(foreground or 0)
