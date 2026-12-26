import io

import pytest
from PIL import Image

from static_core.screenshot_capture import (
    MAX_SCREENSHOT_BYTES,
    MAX_SCREENSHOT_DIMENSION,
    MAX_SCREENSHOT_PIXELS,
    ScreenshotCaptureError,
    capture_primary_screen,
)


def test_capture_primary_screen_is_bounded_and_reencoded_without_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requested = {}

    def fake_grab(*, all_screens: bool):
        requested["all_screens"] = all_screens
        return Image.new("RGB", (3840, 2160), color=(24, 48, 72))

    monkeypatch.setattr("static_core.screenshot_capture.ImageGrab.grab", fake_grab)

    capture = capture_primary_screen()

    assert requested["all_screens"] is False
    assert capture.width <= MAX_SCREENSHOT_DIMENSION
    assert capture.height <= MAX_SCREENSHOT_DIMENSION
    assert capture.width * capture.height <= MAX_SCREENSHOT_PIXELS
    assert len(capture.data) <= MAX_SCREENSHOT_BYTES
    with Image.open(io.BytesIO(capture.data)) as normalized:
        assert normalized.format == "JPEG"
        assert normalized.size == (capture.width, capture.height)
        assert not normalized.getexif()


def test_capture_primary_screen_rejects_unavailable_display(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_grab(*, all_screens: bool):
        raise OSError("display unavailable")

    monkeypatch.setattr("static_core.screenshot_capture.ImageGrab.grab", fail_grab)

    with pytest.raises(ScreenshotCaptureError, match="could not capture"):
        capture_primary_screen()


def test_capture_primary_screen_rejects_invalid_display_dimensions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "static_core.screenshot_capture.ImageGrab.grab",
        lambda **_kwargs: Image.new("RGB", (0, 0)),
    )

    with pytest.raises(ScreenshotCaptureError, match="dimensions are invalid"):
        capture_primary_screen()
