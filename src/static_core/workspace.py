"""Bounded, confirmation-gated text-file operations inside STATIC's private workspace."""

from __future__ import annotations

import hashlib
import os
import secrets
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from threading import RLock

from pydantic import BaseModel, ConfigDict


class WorkspaceError(RuntimeError):
    """A workspace operation cannot be safely completed."""


class WorkspacePreview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    token: str
    relative_path: str
    byte_count: int
    expires_at: datetime
    original_content: str | None = None
    proposed_content: str
    confirmation_required: bool = True


@dataclass(frozen=True)
class _PendingWrite:
    relative_path: str
    content: bytes
    expires_at: datetime
    expected_sha256: str | None = None


class WorkspaceController:
    """Optional bounded text workspace; writes require preview and one-use confirmation."""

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
        self._pending: dict[str, _PendingWrite] = {}
        self._stopped = False
        self._lock = RLock()

    def status(self) -> dict[str, object]:
        return {
            "enabled": self.enabled,
            "write_mode": "preview_confirm_create_or_hash_checked_edit",
            "overwrite_allowed": "only_after_explicit_edit_preview_and_confirmation",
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
                            continue
            except OSError as exc:
                raise WorkspaceError(
                    "STATIC could not safely list the workspace directory."
                ) from exc
        return results

    def read_text(self, relative_path: str) -> dict[str, object]:
        self._require_enabled()
        target = self._resolve(relative_path)
        try:
            if target.is_symlink() or not target.is_file():
                raise WorkspaceError("The requested workspace file does not exist.")
            with target.open("rb") as stream:
                raw = stream.read(self.max_file_bytes + 1)
        except OSError as exc:
            raise WorkspaceError("The workspace file could not be read safely.") from exc
        if len(raw) > self.max_file_bytes:
            raise WorkspaceError("The requested file exceeds the workspace read limit.")
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise WorkspaceError("The workspace file is not UTF-8 text.") from exc
        return {
            "path": PurePosixPath(relative_path.replace("\\", "/")).as_posix(),
            "content": content,
            "byte_count": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }

    def search_text(
        self, query: str, *, limit: int = 50, max_files: int = 200
    ) -> list[dict[str, object]]:
        self._require_enabled()
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise WorkspaceError("Search text must contain 1 to 200 characters.")
        if not 1 <= limit <= 100 or not 1 <= max_files <= 200:
            raise WorkspaceError("Search limits are outside the supported range.")
        self._root()
        needle = query.casefold()
        matches: list[dict[str, object]] = []
        scanned_bytes = 0
        for item in self.list_files(limit=max_files):
            if len(matches) >= limit:
                break
            remaining = 2 * 1024 * 1024 - scanned_bytes
            if remaining <= 0:
                break
            target = self._resolve(str(item["path"]))
            try:
                with target.open("rb") as stream:
                    raw = stream.read(min(self.max_file_bytes, remaining) + 1)
            except OSError:
                continue
            if len(raw) > min(self.max_file_bytes, remaining):
                continue
            scanned_bytes += len(raw)
            try:
                content = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            for line_number, line in enumerate(content.splitlines(), start=1):
                if needle in line.casefold():
                    matches.append(
                        {
                            "path": str(item["path"]),
                            "line": line_number,
                            "excerpt": line[:240],
                        }
                    )
                    if len(matches) >= limit:
                        break
        return matches

    def preview_create(
        self, relative_path: str, content: str, *, now: datetime | None = None
    ) -> WorkspacePreview:
        return self._preview_write(relative_path, content, expected_sha256=None, now=now)

    def preview_edit(
        self,
        relative_path: str,
        content: str,
        *,
        expected_sha256: str,
        now: datetime | None = None,
    ) -> WorkspacePreview:
        self._require_enabled()
        if (
            not isinstance(expected_sha256, str)
            or len(expected_sha256) != 64
            or any(char not in "0123456789abcdef" for char in expected_sha256)
        ):
            raise WorkspaceError("A valid lowercase SHA-256 of the current file is required.")
        target = self._resolve(relative_path)
        try:
            if target.is_symlink() or not target.is_file():
                raise WorkspaceError("The file to edit does not exist.")
            with target.open("rb") as stream:
                current = stream.read(self.max_file_bytes + 1)
        except OSError as exc:
            raise WorkspaceError("The file to edit could not be read safely.") from exc
        if len(current) > self.max_file_bytes:
            raise WorkspaceError("The file to edit exceeds the workspace size limit.")
        try:
            current.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise WorkspaceError("Only existing UTF-8 text files can be edited.") from exc
        if not secrets.compare_digest(hashlib.sha256(current).hexdigest(), expected_sha256):
            raise WorkspaceError("The file changed; read it again before preparing an edit.")
        return self._preview_write(
            relative_path,
            content,
            expected_sha256=expected_sha256,
            now=now,
            original_content=current.decode("utf-8"),
        )

    def _preview_write(
        self,
        relative_path: str,
        content: str,
        *,
        expected_sha256: str | None,
        now: datetime | None,
        original_content: str | None = None,
    ) -> WorkspacePreview:
        with self._lock:
            return self._preview_write_locked(
                relative_path,
                content,
                expected_sha256=expected_sha256,
                now=now,
                original_content=original_content,
            )

    def _preview_write_locked(
        self,
        relative_path: str,
        content: str,
        *,
        expected_sha256: str | None,
        now: datetime | None,
        original_content: str | None = None,
    ) -> WorkspacePreview:
        self._require_enabled()
        if not isinstance(content, str):
            raise WorkspaceError("Only UTF-8 text content is accepted.")
        try:
            encoded = content.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise WorkspaceError("Only valid UTF-8 text content is accepted.") from exc
        if len(encoded) > self.max_file_bytes:
            raise WorkspaceError("The file exceeds the workspace size limit.")
        target = self._resolve(relative_path)
        if expected_sha256 is None and target.exists():
            raise WorkspaceError("The destination already exists; overwriting is disabled.")
        if expected_sha256 is not None and not target.is_file():
            raise WorkspaceError("The file to edit no longer exists.")
        current = now or datetime.now(UTC)
        self._expire(current)
        if len(self._pending) >= self.max_pending:
            raise WorkspaceError("Too many pending workspace previews; wait and try again.")
        token = secrets.token_urlsafe(32)
        expires = current + timedelta(seconds=self.preview_ttl_seconds)
        normalized = PurePosixPath(relative_path.replace("\\", "/")).as_posix()
        self._pending[token] = _PendingWrite(normalized, encoded, expires, expected_sha256)
        return WorkspacePreview(
            token=token,
            relative_path=normalized,
            byte_count=len(encoded),
            expires_at=expires,
            original_content=original_content,
            proposed_content=content,
        )

    def execute_create(self, token: str, *, now: datetime | None = None) -> dict[str, object]:
        result = self._execute_write(token, now=now, expected_edit=False)
        return {
            "created": True,
            "path": result["path"],
            "byte_count": result["byte_count"],
        }

    def execute_edit(self, token: str, *, now: datetime | None = None) -> dict[str, object]:
        result = self._execute_write(token, now=now, expected_edit=True)
        return {
            "edited": True,
            "path": result["path"],
            "byte_count": result["byte_count"],
        }

    def _execute_write(
        self, token: str, *, now: datetime | None, expected_edit: bool
    ) -> dict[str, object]:
        with self._lock:
            return self._execute_write_locked(token, now=now, expected_edit=expected_edit)

    def _execute_write_locked(
        self, token: str, *, now: datetime | None, expected_edit: bool
    ) -> dict[str, object]:
        self._require_enabled()
        current = now or datetime.now(UTC)
        self._expire(current)
        pending = self._pending.get(token)
        if pending is None:
            raise WorkspaceError("Preview token is invalid, expired, or already used.")
        if (pending.expected_sha256 is not None) != expected_edit:
            raise WorkspaceError(
                "Preview token does not match the requested create or edit operation."
            )
        self._pending.pop(token)
        target = self._resolve(pending.relative_path)
        if pending.expected_sha256 is None:
            if target.exists():
                raise WorkspaceError("The destination appeared after preview; no file was written.")
        else:
            try:
                if target.is_symlink() or not target.is_file():
                    raise WorkspaceError("The file changed after preview; no edit was written.")
                with target.open("rb") as stream:
                    current_bytes = stream.read(self.max_file_bytes + 1)
            except OSError as exc:
                raise WorkspaceError(
                    "The file changed after preview; no edit was written."
                ) from exc
            if not secrets.compare_digest(
                hashlib.sha256(current_bytes).hexdigest(), pending.expected_sha256
            ):
                raise WorkspaceError("The file changed after preview; no edit was written.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target = self._resolve(pending.relative_path)
        if pending.expected_sha256 is None and target.exists():
            raise WorkspaceError("The destination appeared after preview; no file was written.")
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".static-write-", suffix=".tmp", dir=target.parent, delete=False
            ) as stream:
                temporary = Path(stream.name)
                stream.write(pending.content)
                stream.flush()
                os.fsync(stream.fileno())
            if pending.expected_sha256 is None:
                if os.name == "nt":
                    os.rename(temporary, target)
                else:
                    os.link(temporary, target)
            else:
                # Hash is checked immediately before publication. An external process
                # can still race this check; callers should close concurrent editors.
                latest = target.read_bytes()
                if not secrets.compare_digest(
                    hashlib.sha256(latest).hexdigest(), pending.expected_sha256
                ):
                    raise WorkspaceError(
                        "The file changed before publication; no edit was written."
                    )
                os.replace(temporary, target)
            temporary.unlink(missing_ok=True)
        except FileExistsError as exc:
            raise WorkspaceError(
                "The destination already exists; no file was overwritten."
            ) from exc
        except WorkspaceError:
            raise
        except OSError as exc:
            raise WorkspaceError("STATIC could not safely write the workspace file.") from exc
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return {
            "written": True,
            "created": pending.expected_sha256 is None,
            "edited": pending.expected_sha256 is not None,
            "path": pending.relative_path,
            "byte_count": len(pending.content),
        }

    def emergency_stop(self) -> None:
        with self._lock:
            self._stopped = True
            self._pending.clear()

    def reset_stop(self) -> None:
        with self._lock:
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
