"""Tests for explicit, read-only Windows desktop inspection."""

from unittest.mock import patch

import pytest

from static_core.windows_intelligence import (
    MAX_WINDOWS,
    WindowsIntelligence,
    WindowsIntelligenceError,
)


def test_windows_inspection_is_disabled_by_default() -> None:
    inspector = WindowsIntelligence()
    assert inspector.status()["available"] is False
    with patch("static_core.windows_intelligence.sys.platform", "win32"):
        with pytest.raises(WindowsIntelligenceError, match="disabled"):
            inspector.inspect()


def test_windows_inspection_fails_closed_off_windows() -> None:
    inspector = WindowsIntelligence(enabled=True)
    with patch("static_core.windows_intelligence.sys.platform", "linux"):
        assert inspector.status()["available"] is False
        with pytest.raises(WindowsIntelligenceError, match="only on Windows"):
            inspector.inspect()


def test_inspection_returns_bounded_metadata_without_persistence(monkeypatch) -> None:
    inspector = WindowsIntelligence(enabled=True)
    monkeypatch.setattr("static_core.windows_intelligence.sys.platform", "win32")
    monkeypatch.setattr(
        "static_core.windows_intelligence._enumerate_windows",
        lambda: (
            [(index, f"Window {index}", "TestWindow") for index in range(MAX_WINDOWS + 5)],
            2,
        ),
    )
    result = inspector.inspect()
    assert result["window_count"] == MAX_WINDOWS
    assert result["truncated"] is True
    assert result["active_window_title"] == "Window 2"
    assert result["windows"][1]["is_foreground"] is True
    assert result["persisted"] is False
    assert result["automatic_monitoring"] is False
    assert "process_id" not in result["windows"][0]


def test_inspection_omits_blank_titles(monkeypatch) -> None:
    inspector = WindowsIntelligence(enabled=True)
    monkeypatch.setattr("static_core.windows_intelligence.sys.platform", "win32")
    monkeypatch.setattr(
        "static_core.windows_intelligence._enumerate_windows",
        lambda: ([(1, "  ", "Hidden"), (2, "Editor", "AppWindow")], 2),
    )
    result = inspector.inspect()
    assert result["window_count"] == 1
    assert result["windows"][0]["title"] == "Editor"


def test_inspection_converts_native_errors_to_safe_message(monkeypatch) -> None:
    inspector = WindowsIntelligence(enabled=True)
    monkeypatch.setattr("static_core.windows_intelligence.sys.platform", "win32")

    def fail():
        raise OSError("native detail")

    monkeypatch.setattr("static_core.windows_intelligence._enumerate_windows", fail)
    with pytest.raises(WindowsIntelligenceError, match="could not provide"):
        inspector.inspect()
