"""Bounded, confirmation-gated text-file creation inside STATIC's private workspace."""

from __future__ import annotations

import os
import secrets
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict


class WorkspaceError(RuntimeError):
    """A workspace operation cannot be safely completed."""


class WorkspacePreview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    token: str
    relative_path: str
    byte_count: int
    expires_at: datetime
    confirmation_required: bool = True


@dataclass(frozen=True)
class _PendingCreate:
    relative_path: str
    content: bytes
    expires_at: datetime


class WorkspaceController:
    """Create new UTF-8 text files only; never overwrite, move, or delete user files."""

    def __init__(
        self,
        root: str | Path,
        *,
        enabled: bool = False,
        preview_ttl_seconds: int = 60,
        max_file_bytes: int = 256 * 1024,
        max_pending: int = 16,
    ) -> None:
        if preview_ttl_seconds < 1 or max_file_bytes < 1 or max_pending < 1:
            raise ValueError("Workspace limits must be positive.")
        self.root = Path(root)
        self.enabled = enabled
        self.preview_ttl_seconds = preview_ttl_seconds
        self.max_file_bytes = max_file_bytes
        self.max_pending = max_pending
        self._pending: dict[str, _PendingCreate] = {}
        self._stopped = False

    def status(self) -> dict[str, object]:
        return {
            "enabled": self.enabled,
            "write_mode": "create_new_text_files_only",
            "overwrite_allowed": False,
            "delete_allowed": False,
            "max_file_bytes": self.max_file_bytes,
            "confirmation_required": True,
        }

    def list_files(self, *, limit: int = 100) -> list[dict[str, object]]:
        self._require_enabled()
        if not 1 <= limit <= 200:
            raise WorkspaceError("Workspace listing limit must be between 1 and 200.")
        root = self._root()
        results: list[dict[str, object]] = []
        # Walk incrementally and stop as soon as the response is full. Avoid
        # rglob()+sorted(), which materializes the entire tree before limiting.
        pending_dirs = [root]
        while pending_dirs and len(results) < limit:
            directory = pending_dirs.pop()
            try:
                with os.scandir(directory) as entries:
                    for entry in entries:
                        if entry.is_symlink():
                            continue
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                pending_dirs.append(Path(entry.path))
                                continue
                            if not entry.is_file(follow_symlinks=False):
                                continue
                            candidate = Path(entry.path)
                            results.append(
                                {
                                    "path": candidate.relative_to(root).as_posix(),
                                    "byte_count": entry.stat(follow_symlinks=False).st_size,
                                }
                            )
                            if len(results) >= limit:
                                break
                        except OSError:
                            # A file may disappear or change while being listed.
                            continue
            except OSError as exc:
                raise WorkspaceError(
                    "STATIC could not safely list the workspace directory."
                ) from exc
        return results

    def read_text(self, relative_path: str) -> dict[str, object]:
        self._require_enabled()
        target = self._resolve(relative_path)
        if not target.exists() or not target.is_file():
            raise WorkspaceError("The requested workspace file does not exist.")
        if target.stat().st_size > self.max_file_bytes:
            raise WorkspaceError("The requested file exceeds the workspace read limit.")
        try:
            content = target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise WorkspaceError("The workspace file could not be read as UTF-8 text.") from exc
        return {
            "path": PurePosixPath(relative_path.replace("\\", "/")).as_posix(),
            "content": content,
            "byte_count": len(content.encode("utf-8")),
        }

    def preview_create(
        self, relative_path: str, content: str, *, now: datetime | None = None
    ) -> WorkspacePreview:
        self._require_enabled()
        if not isinstance(content, str):
            raise WorkspaceError("Only UTF-8 text content is accepted.")
        encoded = content.encode("utf-8")
        if len(encoded) > self.max_file_bytes:
            raise WorkspaceError("The new file exceeds the workspace size limit.")
        target = self._resolve(relative_path)
        if target.exists():
            raise WorkspaceError("The destination already exists; overwriting is disabled.")
        current = now or datetime.now(UTC)
        self._expire(current)
        if len(self._pending) >= self.max_pending:
            raise WorkspaceError("Too many pending workspace previews; wait and try again.")
        token = secrets.token_urlsafe(32)
        expires = current + timedelta(seconds=self.preview_ttl_seconds)
        normalized = PurePosixPath(relative_path.replace("\\", "/")).as_posix()
        self._pending[token] = _PendingCreate(normalized, encoded, expires)
        return WorkspacePreview(
            token=token,
            relative_path=normalized,
            byte_count=len(encoded),
            expires_at=expires,
        )

    def execute_create(self, token: str, *, now: datetime | None = None) -> dict[str, object]:
        self._require_enabled()
        current = now or datetime.now(UTC)
        self._expire(current)
        pending = self._pending.pop(token, None)
        if pending is None:
            raise WorkspaceError("Preview token is invalid, expired, or already used.")
        target = self._resolve(pending.relative_path)
        if target.exists():
            raise WorkspaceError("The destination appeared after preview; no file was written.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target = self._resolve(pending.relative_path)
        if target.exists():
            raise WorkspaceError("The destination appeared after preview; no file was written.")

        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".static-create-", suffix=".tmp", dir=target.parent, delete=False
            ) as stream:
                temporary = Path(stream.name)
                stream.write(pending.content)
                stream.flush()
                os.fsync(stream.fileno())
            if os.name == "nt":
                os.rename(temporary, target)
            else:
                os.link(temporary, target)
            temporary.unlink(missing_ok=True)
        except FileExistsError as exc:
            raise WorkspaceError(
                "The destination already exists; no file was overwritten."
            ) from exc
        except OSError as exc:
            raise WorkspaceError("STATIC could not safely create the workspace file.") from exc
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return {
            "created": True,
            "path": pending.relative_path,
            "byte_count": len(pending.content),
        }

    def emergency_stop(self) -> None:
        self._stopped = True
        self._pending.clear()

    def reset_stop(self) -> None:
        self._stopped = False

    def _require_enabled(self) -> None:
        if not self.enabled:
            raise WorkspaceError("Workspace integration is disabled.")
        if self._stopped:
            raise WorkspaceError("Workspace actions are stopped.")

    def _root(self) -> Path:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            root = self.root.resolve(strict=True)
        except OSError as exc:
            raise WorkspaceError("STATIC could not access its workspace directory.") from exc
        if not root.is_dir():
            raise WorkspaceError("The configured workspace path is not a directory.")
        return root

    def _resolve(self, relative_path: str) -> Path:
        if not isinstance(relative_path, str) or not relative_path or len(relative_path) > 512:
            raise WorkspaceError("A valid relative workspace path is required.")
        if "\x00" in relative_path:
            raise WorkspaceError("Workspace paths cannot contain null characters.")
        pure = PurePosixPath(relative_path.replace("\\", "/"))
        if pure.is_absolute() or not pure.parts or any(part in {".", ".."} for part in pure.parts):
            raise WorkspaceError("Workspace paths must stay inside the configured workspace.")
        if ":" in pure.parts[0]:
            raise WorkspaceError("Drive-qualified workspace paths are not allowed.")
        root = self._root()
        candidate = root.joinpath(*pure.parts)
        current = root
        for part in pure.parts:
            current = current / part
            if current.is_symlink():
                raise WorkspaceError("Symbolic links are not allowed in workspace paths.")
        try:
            resolved = candidate.resolve(strict=False)
        except OSError as exc:
            raise WorkspaceError("The workspace path could not be resolved safely.") from exc
        if not resolved.is_relative_to(root):
            raise WorkspaceError("Workspace paths must stay inside the configured workspace.")
        return candidate

    def _expire(self, now: datetime) -> None:
        self._pending = {
            token: pending for token, pending in self._pending.items() if pending.expires_at > now
        }
