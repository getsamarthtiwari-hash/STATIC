"""Bounded, metadata-stripping image intake for local vision workflows."""

import io
import warnings
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError


MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_WIDTH = 8192
MAX_IMAGE_HEIGHT = 8192
MAX_IMAGE_PIXELS = 24_000_000
MAX_NORMALIZED_BYTES = 12 * 1024 * 1024
SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}


class ImageIntakeError(ValueError):
    """An image was invalid or exceeded a safe intake limit."""


@dataclass(frozen=True)
class NormalizedImage:
    data: bytes
    media_type: str
    format: str
    width: int
    height: int


def normalize_image(data: bytes) -> NormalizedImage:
    """Validate one raster image and re-encode it without source metadata.

    The function does not write files, follow paths, contact a network, or retain
    the submitted bytes. Animated and multi-frame images are rejected.
    """
    if not data:
        raise ImageIntakeError("The image is empty.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ImageIntakeError("The image exceeds the 10 MiB intake limit.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as probe:
                image_format = probe.format
                width, height = probe.size
                frames = getattr(probe, "n_frames", 1)
                if frames != 1:
                    raise ImageIntakeError("Animated or multi-frame images are not supported.")
                if image_format not in SUPPORTED_FORMATS:
                    raise ImageIntakeError("Only JPEG, PNG, and WebP images are supported.")
                if width < 1 or height < 1:
                    raise ImageIntakeError("The image dimensions are invalid.")
                if width > MAX_IMAGE_WIDTH or height > MAX_IMAGE_HEIGHT:
                    raise ImageIntakeError("The image dimensions exceed the 8192-pixel limit.")
                if width * height > MAX_IMAGE_PIXELS:
                    raise ImageIntakeError("The image exceeds the 24-megapixel limit.")
                probe.verify()

            with Image.open(io.BytesIO(data)) as source:
                source.load()
                has_alpha = "A" in source.getbands() or "transparency" in source.info
                normalized = source.convert("RGBA" if has_alpha else "RGB")
                output = io.BytesIO()
                if has_alpha:
                    normalized.save(output, format="PNG", optimize=True)
                    output_format = "PNG"
                    media_type = "image/png"
                else:
                    normalized.save(output, format="JPEG", quality=90, optimize=True)
                    output_format = "JPEG"
                    media_type = "image/jpeg"
                result = output.getvalue()
    except Image.DecompressionBombError as exc:
        raise ImageIntakeError("The image dimensions are unsafe to decode.") from exc
    except Image.DecompressionBombWarning as exc:
        raise ImageIntakeError("The image dimensions are unsafe to decode.") from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        if isinstance(exc, ImageIntakeError):
            raise
        raise ImageIntakeError("The image is malformed or could not be decoded.") from exc

    if len(result) > MAX_NORMALIZED_BYTES:
        raise ImageIntakeError("The normalized image exceeds the 12 MiB processing limit.")

    return NormalizedImage(
        data=result,
        media_type=media_type,
        format=output_format,
        width=width,
        height=height,
    )
