"""Explicit, read-only window discovery and safe foreground focusing on Windows."""

from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass


class WindowControlError(RuntimeError):
    """A safe-to-report window enumeration or focus failure."""


@dataclass(frozen=True)
class VisibleWindow:
    handle: int
    title: str
    is_foreground: bool
    process_id: int


def enumerate_visible_windows(*, limit: int = 100) -> list[VisibleWindow]:
    """List visible top-level window titles on demand; never inspect window contents."""
    if sys.platform != "win32":
        raise WindowControlError("Window discovery is available only on Windows.")
    if limit < 1 or limit > 200:
        raise ValueError("Window discovery limit must be between 1 and 200.")

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    from ctypes import wintypes

    hwnd_type = wintypes.HWND
    bool_type = wintypes.BOOL
    lparam_type = wintypes.LPARAM
    enum_proc_type = ctypes.WINFUNCTYPE(bool_type, hwnd_type, lparam_type)

    user32.EnumWindows.argtypes = [enum_proc_type, lparam_type]
    user32.EnumWindows.restype = bool_type
    user32.IsWindowVisible.argtypes = [hwnd_type]
    user32.IsWindowVisible.restype = bool_type
    user32.GetWindowTextLengthW.argtypes = [hwnd_type]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [hwnd_type, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = hwnd_type
    user32.GetWindowThreadProcessId.argtypes = [hwnd_type, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD

    foreground = user32.GetForegroundWindow()
    foreground_value = int(getattr(foreground, "value", foreground) or 0)
    windows: list[VisibleWindow] = []

    def collect(hwnd, _lparam) -> bool:
        if len(windows) >= limit:
            return True
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(min(length + 1, 513))
        user32.GetWindowTextW(hwnd, buffer, len(buffer))
        title = "".join(
            character if ord(character) >= 32 else " " for character in buffer.value
        ).strip()
        if title:
            process_id = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
            windows.append(
                VisibleWindow(
                    handle=int(getattr(hwnd, "value", hwnd) or 0),
                    title=title[:240],
                    is_foreground=int(getattr(hwnd, "value", hwnd) or 0) == foreground_value,
                    process_id=int(process_id.value),
                )
            )
        return True

    callback = enum_proc_type(collect)
    if not user32.EnumWindows(callback, 0):
        error = ctypes.get_last_error()
        if error:
            raise WindowControlError("Windows could not enumerate visible windows.")
    return windows


def focus_visible_window(handle: int, expected_process_id: int) -> None:
    """Bring one previously selected visible window to the foreground."""
    if sys.platform != "win32":
        raise WindowControlError("Window focusing is available only on Windows.")
    if handle <= 0:
        raise WindowControlError("The selected window reference is invalid.")

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    from ctypes import wintypes

    hwnd_type = wintypes.HWND
    user32.IsWindow.argtypes = [hwnd_type]
    user32.IsWindow.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [hwnd_type]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [hwnd_type]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [hwnd_type, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD

    hwnd = hwnd_type(handle)
    if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
        raise WindowControlError("The selected window is no longer visible.")
    process_id = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
    if int(process_id.value) != expected_process_id:
        raise WindowControlError("The selected window identity changed; refresh the list.")
    if not user32.SetForegroundWindow(hwnd):
        raise WindowControlError("Windows did not allow STATIC to focus that window.")


def set_visible_window_state(
    handle: int, expected_process_id: int, action: str
) -> None:
    """Minimize or restore one previously selected visible window."""
    if sys.platform != "win32":
        raise WindowControlError("Window state changes are available only on Windows.")
    if handle <= 0:
        raise WindowControlError("The selected window reference is invalid.")
    if action not in {"minimize", "restore"}:
        raise WindowControlError("Only minimize and restore actions are supported.")

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    from ctypes import wintypes

    hwnd_type = wintypes.HWND
    user32.IsWindow.argtypes = [hwnd_type]
    user32.IsWindow.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [hwnd_type]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [hwnd_type, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.ShowWindow.argtypes = [hwnd_type, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL

    hwnd = hwnd_type(handle)
    if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
        raise WindowControlError("The selected window is no longer visible.")
    process_id = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
    if int(process_id.value) != expected_process_id:
        raise WindowControlError("The selected window identity changed; refresh the list.")
    command = 6 if action == "minimize" else 9
    user32.ShowWindow(hwnd, command)
