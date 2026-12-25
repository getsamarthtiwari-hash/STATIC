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
