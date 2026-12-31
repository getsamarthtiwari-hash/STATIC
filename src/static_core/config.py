"""Environment-backed application settings."""

import os
import sys
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _user_data_dir() -> Path:
    if os.name == "nt":
        configured = os.environ.get("LOCALAPPDATA")
        base = Path(configured) if configured else Path.home() / "AppData" / "Local"
    else:
        configured = os.environ.get("XDG_DATA_HOME")
        base = Path(configured) if configured else Path.home() / ".local" / "share"
    return base / "STATIC"


def _settings_env_file() -> str | Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / ".env"
    return ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STATIC_", env_file=_settings_env_file(), extra="ignore"
    )

    app_name: str = "STATIC"
    environment: Literal["development", "test", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = Field(default=8765, ge=1024, le=65535)
    log_level: str = "INFO"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2"
    request_timeout_seconds: float = Field(default=60.0, gt=0, le=600)
    memory_enabled: bool = False
    memory_db_path: str = Field(default_factory=lambda: str(_user_data_dir() / "static_memory.db"))
    storage_encryption_enabled: bool = False
    storage_key_path: str = Field(
        default_factory=lambda: str(_user_data_dir() / "storage-key.json")
    )
    task_history_enabled: bool = False
    task_history_db_path: str = Field(
        default_factory=lambda: str(_user_data_dir() / "static_tasks.db")
    )
    research_web_enabled: bool = False
    research_timeout_seconds: float = Field(default=15.0, gt=0, le=60)
    file_search_roots: str = ""
    voice_enabled: bool = False
    voice_model_path: str = ""
    voice_device: Literal["auto", "cpu", "cuda"] = "auto"
    desktop_enabled: bool = False
    workspace_enabled: bool = False
    workspace_root: str = Field(default_factory=lambda: str(_user_data_dir() / "workspace"))
    windows_intelligence_enabled: bool = False
    activity_log_path: str = Field(default_factory=lambda: str(_user_data_dir() / "activity.jsonl"))
    emergency_stop_path: str = Field(
        default_factory=lambda: str(_user_data_dir() / "emergency_stop.flag")
    )

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
            raise ValueError("STATIC_LOG_LEVEL must be CRITICAL, ERROR, WARNING, INFO, or DEBUG")
        return normalized

    @field_validator("host")
    @classmethod
    def require_loopback_host(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("STATIC currently supports loopback hosts only")
        return normalized

    @field_validator("ollama_base_url")
    @classmethod
    def validate_ollama_url(cls, value: str) -> str:
        if any(character.isspace() or ord(character) < 32 for character in value):
            raise ValueError("OLLAMA_BASE_URL must not contain whitespace or control characters")
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("OLLAMA_BASE_URL must be an absolute HTTP(S) URL")
        try:
            _ = parsed.port
        except ValueError as exc:
            raise ValueError("OLLAMA_BASE_URL contains an invalid port") from exc
        if parsed.username or parsed.password:
            raise ValueError("Credentials must not be embedded in OLLAMA_BASE_URL")
        if parsed.query or parsed.fragment:
            raise ValueError("OLLAMA_BASE_URL must not contain a query or fragment")
        hostname = parsed.hostname.lower()
        if hostname != "localhost":
            try:
                address = ip_address(hostname)
            except ValueError as exc:
                raise ValueError("Ollama must be hosted on this device in Phase 1") from exc
            if not address.is_loopback:
                raise ValueError("Ollama must be hosted on this device in Phase 1")
        return value.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
