"""Local-only API for validating and normalizing user-supplied images."""

import base64
import binascii
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from static_core.image_intake import MAX_IMAGE_BYTES, ImageIntakeError, normalize_image
from static_core.safety import safety_controller

router = APIRouter()


class ImageIntakeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    image_base64: str = Field(min_length=4, max_length=((MAX_IMAGE_BYTES + 2) // 3) * 4 + 4)


@router.post("/v1/images/normalize")
async def normalize_uploaded_image(payload: ImageIntakeInput) -> dict[str, object]:
    """Return a bounded, metadata-free image for a later local vision request.

    The endpoint does not persist the image, call a model, or transmit it elsewhere.
    """
    if safety_controller.stopped:
        raise HTTPException(status_code=423, detail="Emergency stop is active.")
    try:
        raw = base64.b64decode(payload.image_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="The image payload is not valid base64.") from exc
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="The image exceeds the 10 MiB intake limit.")
    try:
        image = normalize_image(raw)
    except ImageIntakeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "normalized_image_base64": base64.b64encode(image.data).decode("ascii"),
        "media_type": image.media_type,
        "format": image.format,
        "width": image.width,
        "height": image.height,
        "persisted": False,
        "model_called": False,
        "external_transfer": False,
        "metadata_stripped": True,
        "note": "This is local image validation only; no vision model has been called.",
    }
