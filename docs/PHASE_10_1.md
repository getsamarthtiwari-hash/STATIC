# Phase 10.1 — secure local image intake

## Goal

Introduce a bounded, local-only image intake boundary before any vision-model integration. User-supplied image bytes are validated and normalized in memory; this phase does not invoke a model.

## Supported inputs

- JPEG, PNG, and WebP raster images.
- One frame only; animated and multi-frame images are rejected.
- Maximum input size: 10 MiB.
- Maximum width or height: 8192 pixels.
- Maximum decoded pixel count: 24 megapixels.
- Maximum normalized output: 12 MiB.

## Processing behavior

- Strict base64 validation at the API boundary.
- Pillow verifies and decodes the actual file contents; declared names or extensions are not trusted.
- Images are re-encoded as JPEG or PNG, which removes source EXIF and other metadata.
- Transparent images remain PNG; opaque images are normalized to JPEG.
- No files are written and no image is persisted by this endpoint.
- No model is called and no data is sent to an external service.
- Emergency stop blocks image intake.
- API activity logging records the endpoint operation without recording image bytes.

## API

`POST /v1/images/normalize`

Request JSON contains one `image_base64` field. The response contains a metadata-free normalized image as base64, media type, dimensions, and explicit flags showing that persistence, model invocation, and external transfer did not occur.

The endpoint is intended as a safe intake stage for a later local vision workflow. It does not yet provide image question-answering, screenshot capture, OCR, document extraction, or vision-model execution.

## Validation

Linux and Windows CI are required on the exact pull-request head. Target-device checks are still needed for actual local vision model compatibility, GPU memory behavior, and large-image responsiveness.
