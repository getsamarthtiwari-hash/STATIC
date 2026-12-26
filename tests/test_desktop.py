from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from static_core.desktop import DesktopController, DesktopError
from static_core.window_control import VisibleWindow


def test_desktop_is_disabled_by_default() -> None:
    controller = DesktopController()
    with pytest.raises(DesktopError, match="disabled"):
        controller.preview("calculator")


def test_unknown_application_is_rejected_on_windows() -> None:
    controller = DesktopController(enabled=True)
    with patch("static_core.desktop.sys.platform", "win32"):
        with pytest.raises(DesktopError, match="allowlist"):
            controller.preview("powershell")


def test_preview_token_is_single_use_and_shell_is_never_enabled() -> None:
    controller = DesktopController(enabled=True)
    now = datetime.now(UTC)
    with (
        patch("static_core.desktop.sys.platform", "win32"),
        patch("static_core.desktop.subprocess.Popen") as launch,
    ):
        preview = controller.preview("calculator", now=now)
        result = controller.execute(preview.token, now=now)
        assert result == {"launched": "calculator"}
        launch.assert_called_once_with(["calc.exe"], shell=False, close_fds=True)
        with pytest.raises(DesktopError, match="invalid"):
            controller.execute(preview.token, now=now)


def test_expired_preview_is_rejected() -> None:
    controller = DesktopController(enabled=True, preview_ttl_seconds=1)
    now = datetime.now(UTC)
    with patch("static_core.desktop.sys.platform", "win32"):
        preview = controller.preview("notepad", now=now)
        with pytest.raises(DesktopError, match="invalid"):
            controller.execute(preview.token, now=now + timedelta(seconds=2))


def test_emergency_stop_invalidates_previews() -> None:
    controller = DesktopController(enabled=True)
    with patch("static_core.desktop.sys.platform", "win32"):
        preview = controller.preview("paint")
        controller.emergency_stop()
        with pytest.raises(DesktopError, match="stopped"):
            controller.execute(preview.token)


def test_window_focus_requires_listing_preview_and_single_use_confirmation() -> None:
    controller = DesktopController(enabled=True)
    now = datetime.now(UTC)
    with (
        patch("static_core.desktop.sys.platform", "win32"),
        patch(
            "static_core.desktop.enumerate_visible_windows",
            return_value=[VisibleWindow(1234, "Notepad - notes", True, 4321)],
        ),
        patch("static_core.desktop.focus_visible_window") as focus,
    ):
        windows = controller.list_windows(now=now)
        assert len(windows) == 1
        assert windows[0]["title"] == "Notepad - notes"
        assert windows[0]["is_foreground"] is True
        assert "handle" not in windows[0]

        preview = controller.preview_focus(str(windows[0]["window_token"]), now=now)
        assert preview["title"] == "Notepad - notes"
        result = controller.focus_window(str(preview["token"]), now=now)

        assert result == {"focused": "Notepad - notes"}
        focus.assert_called_once_with(1234, 4321)
        with pytest.raises(DesktopError, match="invalid"):
            controller.focus_window(str(preview["token"]), now=now)


def test_window_selection_expires_and_emergency_stop_invalidates_it() -> None:
    controller = DesktopController(enabled=True, preview_ttl_seconds=1)
    now = datetime.now(UTC)
    with (
        patch("static_core.desktop.sys.platform", "win32"),
        patch(
            "static_core.desktop.enumerate_visible_windows",
            return_value=[VisibleWindow(1234, "Calculator", False, 4321)],
        ),
    ):
        windows = controller.list_windows(now=now)
        with pytest.raises(DesktopError, match="invalid or expired"):
            controller.preview_focus(
                str(windows[0]["window_token"]),
                now=now + timedelta(seconds=2),
            )

        windows = controller.list_windows(now=now)
        controller.emergency_stop()
        with pytest.raises(DesktopError, match="stopped"):
            controller.preview_focus(str(windows[0]["window_token"]), now=now)


def test_window_control_is_windows_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from static_core.window_control import (
        WindowControlError,
        enumerate_visible_windows,
        focus_visible_window,
        set_visible_window_state,
    )

    monkeypatch.setattr("static_core.window_control.sys.platform", "linux")
    with pytest.raises(WindowControlError, match="only on Windows"):
        enumerate_visible_windows()
    with pytest.raises(WindowControlError, match="only on Windows"):
        focus_visible_window(1234, 4321)
    with pytest.raises(WindowControlError, match="only on Windows"):
        set_visible_window_state(1234, 4321, "minimize")


def test_window_state_requires_preview_and_confirmation() -> None:
    controller = DesktopController(enabled=True)
    now = datetime.now(UTC)
    with (
        patch("static_core.desktop.sys.platform", "win32"),
        patch(
            "static_core.desktop.enumerate_visible_windows",
            return_value=[VisibleWindow(5678, "Calculator", False, 9876)],
        ),
        patch("static_core.desktop.set_visible_window_state") as change_state,
    ):
        windows = controller.list_windows(now=now)
        preview = controller.preview_window_state(
            str(windows[0]["window_token"]), "minimize", now=now
        )
        assert preview["action"] == "minimize"
        assert preview["title"] == "Calculator"

        result = controller.execute_window_state(str(preview["token"]), now=now)

        assert result == {"action": "minimize", "window": "Calculator"}
        change_state.assert_called_once_with(5678, 9876, "minimize")
        with pytest.raises(DesktopError, match="invalid"):
            controller.execute_window_state(str(preview["token"]), now=now)


def test_window_state_rejects_unsupported_action_and_emergency_stop_clears_tokens() -> None:
    controller = DesktopController(enabled=True)
    now = datetime.now(UTC)
    with (
        patch("static_core.desktop.sys.platform", "win32"),
        patch(
            "static_core.desktop.enumerate_visible_windows",
            return_value=[VisibleWindow(5678, "Calculator", False, 9876)],
        ),
    ):
        windows = controller.list_windows(now=now)
        with pytest.raises(DesktopError, match="Only minimize and restore"):
            controller.preview_window_state(
                str(windows[0]["window_token"]), "close", now=now
            )

        windows = controller.list_windows(now=now)
        preview = controller.preview_window_state(
            str(windows[0]["window_token"]), "restore", now=now
        )
        controller.emergency_stop()
        with pytest.raises(DesktopError, match="stopped"):
            controller.execute_window_state(str(preview["token"]), now=now)
