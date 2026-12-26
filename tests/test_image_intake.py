import base64
import io

import httpx
import pytest
from PIL import Image

from static_core.api import app
from static_core.image_intake import ImageIntakeError, normalize_image


def make_image(
    image_format: str = "PNG",
    size: tuple[int, int] = (32, 24),
    *,
    frames: int = 1,
) -> bytes:
    output = io.BytesIO()
    images = [Image.new("RGB", size, color=(30 + index, 80, 120)) for index in range(frames)]
    if frames > 1:
        images[0].save(
            output,
            format=image_format,
            save_all=True,
            append_images=images[1:],
            duration=100,
            loop=0,
        )
    else:
        images[0].save(output, format=image_format)
    return output.getvalue()


def test_normalize_png_strips_metadata_and_returns_jpeg() -> None:
    result = normalize_image(make_image("PNG"))
    assert result.format == "JPEG"
    assert result.media_type == "image/jpeg"
    assert (result.width, result.height) == (32, 24)
    with Image.open(io.BytesIO(result.data)) as image:
        assert image.format == "JPEG"
        assert not image.getexif()


def test_normalize_transparent_png_preserves_alpha() -> None:
    output = io.BytesIO()
    Image.new("RGBA", (12, 9), color=(1, 2, 3, 100)).save(output, format="PNG")
    result = normalize_image(output.getvalue())
    assert result.format == "PNG"
    assert result.media_type == "image/png"


def test_reject_empty_or_oversized_input() -> None:
    with pytest.raises(ImageIntakeError):
        normalize_image(b"")
    with pytest.raises(ImageIntakeError, match="10 MiB"):
        normalize_image(b"x" * (10 * 1024 * 1024 + 1))


def test_reject_unsupported_and_malformed_images() -> None:
    with pytest.raises(ImageIntakeError, match="JPEG, PNG, and WebP"):
        normalize_image(make_image("GIF"))
    with pytest.raises(ImageIntakeError, match="malformed"):
        normalize_image(b"not an image")


def test_reject_animated_images() -> None:
    with pytest.raises(ImageIntakeError, match="multi-frame"):
        normalize_image(make_image("GIF", frames=2))


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest.mark.asyncio
async def test_image_normalize_endpoint_returns_metadata_free_image(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(
        "/v1/images/normalize",
        json={"image_base64": base64.b64encode(make_image()).decode("ascii")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["media_type"] == "image/jpeg"
    assert payload["metadata_stripped"] is True
    assert payload["persisted"] is False
    assert payload["model_called"] is False
    decoded = base64.b64decode(payload["normalized_image_base64"])
    with Image.open(io.BytesIO(decoded)) as image:
        assert image.format == "JPEG"
        assert not image.getexif()


@pytest.mark.asyncio
async def test_image_normalize_endpoint_rejects_invalid_base64(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post("/v1/images/normalize", json={"image_base64": "not base64!"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_image_normalize_endpoint_rejects_animated_input(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(
        "/v1/images/normalize",
        json={"image_base64": base64.b64encode(make_image("GIF", frames=2)).decode("ascii")},
    )
    assert response.status_code == 422
