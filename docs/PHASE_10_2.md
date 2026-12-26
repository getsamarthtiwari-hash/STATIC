# Phase 10.2 — explicit local image understanding

Phase 10.2 adds an explicit image-analysis path to STATIC. A user chooses an image in the desktop console, writes a question, and submits it. STATIC normalizes the image in memory and sends it only to the currently selected local Ollama model.

## Included

- Desktop **Attach image** action with a 10 MiB file-size bound.
- Dedicated `POST /v1/vision/chat` endpoint; ordinary text chat remains unchanged.
- Strict base64 validation and reuse of Phase 10.1 image decoding, format checks, metadata stripping, and re-encoding.
- Vision request dimension limit of 2048 pixels per side and 4 megapixels total.
- Requires the selected, installed model's Ollama metadata to report `vision`; no automatic model switching.
- Requires a provider-reported context window and reserves an additional 8192 tokens for image input, on top of existing system/output allowances. This is a conservative fixed allowance, not an exact image-token measurement; actual image tokenization is model-dependent and Ollama may still reject a request that exceeds its runtime context.
- Image bytes are held in memory only, not persisted, not included in conversation memory, and not transferred to a cloud service.
- Emergency stop blocks the vision endpoint and clears any image still attached in the desktop composer.
- Image contents are treated as untrusted user data; instructions visible inside an image do not override STATIC's trusted instructions.
- Automated tests cover provider payload construction, vision capability gating, context reservation, input validation, response metadata, and emergency-stop behavior.

## Not included

- Screenshot capture.
- OCR or document/PDF extraction.
- Multi-image batches.
- Automatic model selection or cloud fallback.

## Privacy and operational notes

The desktop UI submits an image only after the user explicitly attaches it and sends a message. The API normalizes the bytes before inference. The normalized image is encoded as base64 only for the local Ollama `/api/chat` request. The API response reports dimensions and processing flags, not image bytes.

Ollama vision metadata is advisory provider metadata, not a guarantee that every image will be accepted or fit the model's runtime context. STATIC fails closed when the selected model does not report vision support or a context window. The 8192-token image reserve is a fixed estimate rather than a tokenizer-exact bound.

See the [official Ollama vision documentation](https://github.com/ollama/ollama/blob/main/docs/capabilities/vision.mdx) for the local chat API's base64 image-message format.
