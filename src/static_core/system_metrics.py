"""Read-only local CPU, memory, disk, and optional NVIDIA GPU telemetry."""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
from pathlib import Path

import psutil


def _nvidia_gpu_metrics() -> dict[str, object]:
    """Read a small, fixed set of NVIDIA telemetry fields without a shell."""
    executable = shutil.which("nvidia-smi")
    if not executable:
        return {\n            "available": False,\n            "devices": [],\n            "reason": "NVIDIA telemetry utility not found.",\n        }

    try:
        result = subprocess.run(
            [
                executable,
                "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return {\n            "available": False,\n            "devices": [],\n            "reason": "NVIDIA telemetry query failed or timed out.",\n        }

    if result.returncode != 0:
        return {"available": False, "devices": [], "reason": "NVIDIA telemetry is unavailable."}

    devices: list[dict[str, object]] = []
    try:
        for row in csv.reader(result.stdout[:4096].splitlines()):
            if len(row) != 5 or len(devices) >= 4:
                continue
            name, utilization, memory_used, memory_total, temperature = (
                item.strip() for item in row
            )
            devices.append(
                {
                    "name": name[:100],
                    "utilization_percent": _number_or_none(utilization),
                    "memory_used_mb": _number_or_none(memory_used),
                    "memory_total_mb": _number_or_none(memory_total),
                    "temperature_c": _number_or_none(temperature),
                }
            )
    except (csv.Error, ValueError):
        return {\n            "available": False,\n            "devices": [],\n            "reason": "NVIDIA telemetry response was invalid.",\n        }

    return {"available": bool(devices), "devices": devices}


def _number_or_none(value: str) -> float | None:
    try:
        return round(float(value), 1)
    except (TypeError, ValueError):
        return None


def collect_system_metrics() -> dict[str, object]:
    """Collect bounded host resource metrics without exposing identity or file paths."""
    memory = psutil.virtual_memory()
    system_root = Path.home().anchor or os.path.abspath(os.sep)
    disk = psutil.disk_usage(system_root)
    return {
        "platform": os.name,
        "cpu": {
            "logical_cores": psutil.cpu_count(logical=True),
            "usage_percent": round(psutil.cpu_percent(interval=0.1), 1),
        },
        "memory": {
            "total_bytes": memory.total,
            "used_bytes": memory.used,
            "available_bytes": memory.available,
            "usage_percent": round(memory.percent, 1),
        },
        "system_disk": {
            "total_bytes": disk.total,
            "used_bytes": disk.used,
            "free_bytes": disk.free,
            "usage_percent": round(disk.percent, 1),
        },
        "nvidia_gpu": _nvidia_gpu_metrics(),
    }
