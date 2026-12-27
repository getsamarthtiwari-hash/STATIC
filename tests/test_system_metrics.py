"""Tests for bounded local system telemetry."""

from types import SimpleNamespace

import psutil

from static_core.system_metrics import _nvidia_gpu_metrics, collect_system_metrics


def test_collect_system_metrics_reports_resources_without_identity(monkeypatch):
    monkeypatch.setattr(psutil, "cpu_count", lambda logical=True: 20)
    monkeypatch.setattr(psutil, "cpu_percent", lambda interval: 17.5)
    monkeypatch.setattr(
        psutil,
        "virtual_memory",
        lambda: SimpleNamespace(total=32_000, used=16_000, available=16_000, percent=50.0),
    )
    monkeypatch.setattr(
        psutil,
        "disk_usage",
        lambda _path: SimpleNamespace(total=100_000, used=25_000, free=75_000, percent=25.0),
    )
    monkeypatch.setattr("static_core.system_metrics.shutil.which", lambda _name: None)

    result = collect_system_metrics()

    assert result["cpu"] == {"logical_cores": 20, "usage_percent": 17.5}
    assert result["memory"]["usage_percent"] == 50.0
    assert result["system_disk"]["usage_percent"] == 25.0
    assert result["nvidia_gpu"]["available"] is False
    assert "hostname" not in result
    assert "username" not in result


def test_nvidia_gpu_metrics_parses_only_fixed_telemetry_fields(monkeypatch):
    monkeypatch.setattr(
        "static_core.system_metrics.shutil.which", lambda _name: "C:/NVIDIA/nvidia-smi.exe"
    )
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        return SimpleNamespace(
            returncode=0,
            stdout="NVIDIA GeForce RTX 5080 Laptop GPU, 42, 1024, 16384, 65\n",
        )

    monkeypatch.setattr("static_core.system_metrics.subprocess.run", fake_run)
    result = _nvidia_gpu_metrics()

    assert result["available"] is True
    assert result["devices"] == [
        {
            "name": "NVIDIA GeForce RTX 5080 Laptop GPU",
            "utilization_percent": 42.0,
            "memory_used_mb": 1024.0,
            "memory_total_mb": 16384.0,
            "temperature_c": 65.0,
        }
    ]
    assert captured["command"][0].endswith("nvidia-smi.exe")
    assert (
        "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu"
        in (captured["command"])
    )
    assert "shell" not in captured["kwargs"]
    assert captured["kwargs"]["timeout"] == 2


def test_nvidia_gpu_metrics_handles_missing_utility_and_query_errors(monkeypatch):
    monkeypatch.setattr("static_core.system_metrics.shutil.which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(
        "static_core.system_metrics.subprocess.run",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=1, stdout=""),
    )
    result = _nvidia_gpu_metrics()
    assert result["available"] is False
    assert result["devices"] == []
