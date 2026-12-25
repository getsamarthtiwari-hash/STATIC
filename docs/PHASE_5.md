# Phase 5 — Voice Intelligence

## Delivered
- Voice is disabled by default and has no always-on or wake-word capture.
- Push-to-talk session lifecycle: one active session, explicit start and stop, and session-bound transcription.
- Optional faster-whisper recognizer configured with an existing local model directory only; no model download is initiated.
- Optional pyttsx3 local speech synthesizer that returns WAV audio.
- API: GET /v1/voice/status, POST /v1/voice/session/start, POST /v1/voice/session/{session_id}/stop, POST /v1/voice/transcribe, and POST /v1/voice/speak.
- WAV input is validated as PCM, mono/stereo, 16-bit, supported sample rate, maximum 5 MiB and 30 seconds. TTS text is limited to 4,000 characters and output to 10 MiB.
- Voice audio is not retained by the application. The recognizer's temporary WAV file is deleted after processing.

## Configuration
Voice remains off unless explicitly enabled:

```dotenv
STATIC_VOICE_ENABLED=false
# Point to an already-downloaded faster-whisper model directory; no automatic download.
STATIC_VOICE_MODEL_PATH=
```

Install the optional dependencies with `pip install -e ".[voice,desktop,dev]"`. Download and place a compatible faster-whisper model locally before setting the model path. Speech recognition automatically selects CUDA/float16 when CTranslate2 reports an available CUDA device, and falls back to CPU/int8 if automatic CUDA initialization fails. Set `STATIC_VOICE_DEVICE=cpu` or `cuda` to override auto selection. CUDA runtime and cuDNN compatibility depend on the installed CTranslate2 build and local Windows environment. TTS uses the locally installed system voice engine.

## Push-to-talk flow
1. The client checks voice status and requests a session start after the user presses the microphone control.
2. The client captures audio only during that explicit session and submits a bounded PCM WAV payload to the transcription endpoint.
3. A successful transcription consumes the session. The user can also stop the session explicitly; stale session IDs are rejected. If recognition is already running, stop invalidates the session and discards its eventual result; the underlying CPU worker may finish its bounded inference.
4. The client may send text to the speech endpoint after the user requests spoken output. Returned WAV bytes are not stored by STATIC.

## Trust and privacy boundaries
- No background microphone capture, wake-word listener, hidden recording, cloud audio provider, or automatic transcript persistence.
- The Windows desktop UI now provides explicit hold-to-talk capture through the optional `sounddevice` adapter. Recording starts only after a push-to-talk session is accepted and stops when the user releases the button.
- Only pre-existing local recognition models are loaded. No model downloads occur at runtime.
- Audio content is untrusted input. Transcription is plain text and grants no permissions or execution capability.
- Temporary audio files are deleted on completion; crash/power-loss cleanup of OS temporary files is not guaranteed.
- Speech synthesis depends on a locally installed engine and voice. Engine availability varies by Windows installation.

## Explicit limitations
No wake word, continuous listening, streaming partial transcripts, speaker identification, voice biometrics, audio memory, remote transcription, or automatic speech-triggered desktop actions. Device selection and real-world microphone permission behavior still require target-Windows validation. Recognition uses CPU/int8 in this phase; GPU acceleration and latency tuning are deferred to final hardware validation.

## Validation
GitHub Actions CI passed on the Phase 5 branch head: lint passed, formatting passed, **75 automated tests passed**, and total coverage was **82%**. Tests cover WAV validation, size/duration limits, session lifecycle, stale-session rejection, interruption result invalidation, local model path checks, and API disabled-state behavior. Target Windows microphone, local model, and system TTS validation remains deferred until all eight phases are implemented.
