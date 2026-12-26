# STATIC — packaged Windows quick start

## First launch
1. Install and start Ollama locally, then run ollama pull llama3.2 (or pull another model and select it in STATIC).
2. Run STATIC-Setup-0.9.0-x64.exe and follow the per-user installer. It creates a default .env only if one does not already exist and adds a Start Menu shortcut.
3. Launch STATIC from the Start Menu.

For portable use, place STATIC.exe and .env.example in one folder, copy .env.example to .env, then launch the executable.

STATIC reads the adjacent .env file when packaged. The installer preserves that configuration file across upgrades and uninstall. Persistent notes, saved conversations, activity records, and the emergency-stop latch are stored under %LOCALAPPDATA%/STATIC and are not removed by uninstall.

## Optional features
- Memory: set STATIC_MEMORY_ENABLED=true. Conversation saving remains off until you select the UI checkbox.
- Web research: set STATIC_RESEARCH_WEB_ENABLED=true. This sends explicit research queries to the configured public search provider.
- File research: set STATIC_FILE_SEARCH_ROOTS to semicolon-separated folders that STATIC may search read-only.
- Voice: set STATIC_VOICE_ENABLED=true, set STATIC_VOICE_MODEL_PATH to an existing local faster-whisper model folder, and keep STATIC_VOICE_DEVICE=auto to prefer CUDA when available with CPU fallback. The microphone button records only while held.
- Desktop apps: set STATIC_DESKTOP_ENABLED=true. Calculator, Notepad, Paint, File Explorer, Task Manager, Snipping Tool, and Control Panel launches still require preview and confirmation.

Restart STATIC after changing configuration. Optional features remain disabled by default.

## Privacy and safety
- STATIC's API binds to loopback; do not expose it to a LAN or public network. The API has no authentication and is intended for a single local user session.
- No always-on microphone, wake word, automatic transcript submission, or cloud audio processing is included.
- Model output cannot execute shell commands or launch applications.
- SQLite memory is local but not encrypted at rest. Protect the Windows account and device storage.
- Emergency stop blocks new protected requests. It does not terminate inference already underway or close applications already launched.

## Troubleshooting
- If STATIC cannot connect to Ollama, confirm Ollama is running and the configured model is installed.
- If microphone capture is unavailable, check Windows microphone privacy permissions.
- CUDA speech recognition depends on the installed CTranslate2 build and compatible CUDA/cuDNN runtime. With auto, STATIC falls back to CPU/int8 if CUDA cannot initialize.
- If port 8765 is occupied, set STATIC_PORT to another free local port in .env and restart.
- Keep STATIC_HOST at `127.0.0.1` (or another supported loopback address). Non-loopback hosts are rejected.
- Keep STATIC_OLLAMA_BASE_URL pointed at Ollama on this device. Remote Ollama endpoints, embedded credentials, query strings, and URL fragments are rejected.
- Use only standard log levels: CRITICAL, ERROR, WARNING, INFO, or DEBUG.

## Release integrity
The current installer is not code-signed. Download release artifacts only from the project's GitHub Actions run/release page and verify any published checksum before running them. Do not treat an unsigned installer as proof of publisher identity. The CI installer smoke test checks install/uninstall behavior on a clean hosted Windows runner; it does not replace a first-run check on the target PC.
