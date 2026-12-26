import os
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from static_core.config import Settings


@pytest.mark.parametrize("level", ["critical", "ERROR", " Warning ", "info", "DEBUG"])
def test_log_level_is_normalized(level: str) -> None:
    assert Settings(log_level=level).log_level == level.strip().upper()


@pytest.mark.parametrize("level", ["TRACE", "VERBOSE", "", "INFO;print(1)"])
def test_unknown_log_levels_are_rejected(level: str) -> None:
    with pytest.raises(ValidationError):
        Settings(log_level=level)


def test_loopback_host_is_default() -> None:
    settings = Settings()
    assert settings.host == "127.0.0.1"
    assert settings.task_history_enabled is False


@pytest.mark.parametrize(
    ("host", "expected"),
    [("LOCALHOST", "localhost"), (" 127.0.0.1 ", "127.0.0.1"), ("::1", "::1")],
)
def test_loopback_host_is_normalized(host: str, expected: str) -> None:
    assert Settings(host=host).host == expected


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "example.com"])
def test_non_loopback_host_is_rejected(host: str) -> None:
    with pytest.raises(ValidationError):
        Settings(host=host)


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com:11434",
        "http://192.168.1.10:11434",
        "http://user:password@localhost:11434",
        "http://localhost:bad-port",
        "http://localhost:11434/?token=secret",
        "http://localhost:11434/#fragment",
        "http://localhost:11434/path with spaces",
    ],
)
def test_non_local_or_credentialed_ollama_urls_are_rejected(url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(ollama_base_url=url)


def test_local_ollama_url_is_accepted() -> None:
    assert Settings(ollama_base_url="http://localhost:11434/").ollama_base_url == (
        "http://localhost:11434"
    )


def test_default_data_paths_are_scoped_to_user_data_directory(monkeypatch, tmp_path):
    from static_core.config import _user_data_dir

    if os.name == "nt":
        monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    else:
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert _user_data_dir() == tmp_path / "STATIC"
    settings = Settings()
    assert Path(settings.memory_db_path).parent == tmp_path / "STATIC"
    assert Path(settings.task_history_db_path).parent == tmp_path / "STATIC"
    assert Path(settings.activity_log_path).parent == tmp_path / "STATIC"
    assert Path(settings.emergency_stop_path).parent == tmp_path / "STATIC"


def test_packaged_environment_file_is_resolved_next_to_executable(monkeypatch, tmp_path):
    from static_core.config import _settings_env_file

    executable = tmp_path / "STATIC.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(executable))
    assert _settings_env_file() == tmp_path / ".env"


def test_example_environment_has_separate_voice_settings() -> None:
    example = Path(__file__).resolve().parents[1] / ".env.example"
    lines = example.read_text(encoding="utf-8").splitlines()
    assert "STATIC_VOICE_MODEL_PATH=" in lines
    assert "STATIC_VOICE_DEVICE=auto" in lines
    assert "STATIC_TASK_HISTORY_ENABLED=false" in lines
    assert not any(r"\nSTATIC_VOICE_DEVICE" in line for line in lines)
