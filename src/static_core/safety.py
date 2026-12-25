"""Persistent emergency-stop latch for permission-gated capabilities."""

from __future__ import annotations

from pathlib import Path
from threading import RLock

from static_core.config import get_settings


class SafetyController:
    def __init__(self, flag_path: str = "data/emergency_stop.flag") -> None:
        self.flag_path = Path(flag_path)
        self._lock = RLock()
        self._stopped = self.flag_path.exists()

    @property
    def stopped(self) -> bool:
        with self._lock:
            return self._stopped

    def stop(self) -> None:
        with self._lock:
            self.flag_path.parent.mkdir(parents=True, exist_ok=True)
            self.flag_path.write_text("STATIC emergency stop is active.\n", encoding="utf-8")
            self._stopped = True

    def resume(self, *, confirmed: bool) -> None:
        if not confirmed:
            raise ValueError("Explicit confirmation is required to re-arm STATIC.")
        with self._lock:
            self.flag_path.unlink(missing_ok=True)
            self._stopped = False


safety_controller = SafetyController(get_settings().emergency_stop_path)
