from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from static_core.desktop import DesktopController, DesktopError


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


@pytest.mark.parametrize(
    ("app_id", "executable"),
    [
        ("calculator", "calc.exe"),
        ("notepad", "notepad.exe"),
        ("paint", "mspaint.exe"),
        ("file_explorer", "explorer.exe"),
        ("task_manager", "taskmgr.exe"),
        ("snipping_tool", "SnippingTool.exe"),
        ("control_panel", "control.exe"),
    ],
)
def test_allowlisted_windows_apps_use_fixed_shell_free_launch(app_id, executable) -> None:
    controller = DesktopController(enabled=True)
    with (
        patch("static_core.desktop.sys.platform", "win32"),
        patch("static_core.desktop.subprocess.Popen") as launch,
    ):
        preview = controller.preview(app_id)
        assert preview.app_id == app_id
        assert controller.execute(preview.token) == {"launched": app_id}
        launch.assert_called_once_with([executable], shell=False, close_fds=True)


def test_available_apps_are_the_fixed_allowlist() -> None:
    controller = DesktopController(enabled=True)
    with patch("static_core.desktop.sys.platform", "win32"):
        assert controller.available_apps == [
            "calculator",
            "control_panel",
            "file_explorer",
            "notepad",
            "paint",
            "snipping_tool",
            "task_manager",
        ]


def test_unknown_applications_remain_rejected() -> None:
    controller = DesktopController(enabled=True)
    with patch("static_core.desktop.sys.platform", "win32"):
        for app_id in ("powershell", "cmd", "python", "terminal"):
            with pytest.raises(DesktopError, match="allowlist"):
                controller.preview(app_id)
