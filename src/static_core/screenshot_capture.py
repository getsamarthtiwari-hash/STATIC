"""Explicit, bounded primary-display screenshot capture for local analysis."""

import io
import math
from dataclasses import dataclass

from PIL import Image, ImageGrab

MAX_SCREENSHOT_DIMENSION = 2048
MAX_SCREENSHOT_PIXELS = 4_000_000
MAX_SCREENSHOT_BYTES = 10 * 1024 * 1024


class ScreenshotCaptureError(RuntimeError):
    """The display screenshot could not be captured or safely normalized."""


@dataclass(frozen=True)
class ScreenshotCapture:
    """An in-memory normalized screenshot and its display dimensions."""

    data: bytes
    preview: Image.Image
    width: int
    height: int


def capture_primary_screen() -> ScreenshotCapture:
    """Capture the primary display only, normalize in memory, and return a preview.

    This function is called only from an explicit desktop UI action. It does not
    save files, run in the background, or transmit the screenshot anywhere.
    """
    try:
        captured = ImageGrab.grab(all_screens=False)
    except (OSError, RuntimeError) as exc:
        raise ScreenshotCaptureError(
            "STATIC could not capture the primary display on this device."
        ) from exc

    width, height = captured.size
    if width < 1 or height < 1:
        raise ScreenshotCaptureError("The captured display dimensions are invalid.")

    scale = min(
        1.0,
        MAX_SCREENSHOT_DIMENSION / max(width, height),
        math.sqrt(MAX_SCREENSHOT_PIXELS / (width * height)),
    )
    target_size = (
        max(1, int(width * scale)),
        max(1, int(height * scale)),
    )
    normalized = captured.convert("RGB")
    if target_size != normalized.size:
        normalized = normalized.resize(target_size, Image.Resampling.LANCZOS)

    output = io.BytesIO()
    for quality in (88, 80, 72, 64):
        output.seek(0)
        output.truncate(0)
        normalized.save(output, format="JPEG", quality=quality, optimize=True)
        if output.tell() <= MAX_SCREENSHOT_BYTES:
            break
    else:
        raise ScreenshotCaptureError(
            "The screenshot could not be reduced below the 10 MiB safety limit."
        )

    data = output.getvalue()
    return ScreenshotCapture(
        data=data,
        preview=normalized.copy(),
        width=normalized.width,
        height=normalized.height,
    )
