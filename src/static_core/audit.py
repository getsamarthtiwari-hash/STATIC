"""Privacy-minimizing local activity log; request content and secrets are never recorded."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock


class ActivityLog:
    def __init__(self, path: str = "data/activity.jsonl", *, max_bytes: int = 2_000_000) -> None:
        self.path = Path(path)
        self.max_bytes = max_bytes
        self._lock = Lock()

    def record(self, event: str, *, outcome: str = "ok") -> None:
        if not event or len(event) > 80 or not event.replace("_", "").isalnum():
            raise ValueError("Invalid activity event.")
        if outcome not in {"ok", "blocked", "error"}:
            raise ValueError("Invalid activity outcome.")
        record = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": event,
            "outcome": outcome,
        }
        encoded = (json.dumps(record, separators=(",", ":")) + "\n").encode("utf-8")
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists() and self.path.stat().st_size + len(encoded) > self.max_bytes:
                rotated = self.path.with_suffix(self.path.suffix + ".1")
                rotated.unlink(missing_ok=True)
                self.path.replace(rotated)
            descriptor = os.open(self.path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
            try:
                os.write(descriptor, encoded)
            finally:
                os.close(descriptor)
