"""Read-only research and local-file discovery adapters."""

from __future__ import annotations

import asyncio
import ipaddress
import os
import stat
from collections.abc import Iterable
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ResearchSource(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_type: str
    title: str = Field(min_length=1, max_length=500)
    uri: str = Field(min_length=1, max_length=2048)
    snippet: str = Field(default="", max_length=4000)
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ResearchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    query: str = Field(min_length=2, max_length=1000)
    include_web: bool = True
    include_files: bool = True
    max_results: int = Field(default=5, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Research query must contain at least two non-space characters.")
        return normalized

    @model_validator(mode="after")
    def require_agent(self) -> ResearchQuery:
        if not self.include_web and not self.include_files:
            raise ValueError("At least one research source must be selected.")
        return self


class SearchBackend:
    """Structural interface for a bounded web search backend."""

    async def search(self, query: str, limit: int) -> list[ResearchSource]:
        raise NotImplementedError


class _DuckDuckGoParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.results: list[dict[str, str]] = []
        self._current: dict[str, str] | None = None
        self._capture: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        classes = (values.get("class") or "").split()
        if tag == "a" and "result__a" in classes:
            self._current = {"url": values.get("href") or "", "title": ""}
            self._capture = "title"
        elif tag in {"a", "div", "td"} and "result__snippet" in classes:
            if self.results:
                self._current = self.results[-1]
                self._capture = "snippet"

    def handle_data(self, data: str) -> None:
        if self._current is not None and self._capture:
            key = self._capture
            self._current[key] = (self._current.get(key, "") + data).strip()

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._capture == "title" and self._current is not None:
            self.results.append(self._current)
            self._current = None
            self._capture = None
        elif tag in {"a", "div", "td"} and self._capture == "snippet":
            self._capture = None
            self._current = None


def _safe_public_https_url(raw_url: str) -> str | None:
    candidate = unquote(raw_url)
    try:
        parsed = urlsplit(candidate)
    except ValueError:
        return None
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return None
    hostname = parsed.hostname.lower()
    if hostname == "localhost" or hostname.endswith(".localhost"):
        return None
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return candidate if "." in hostname else None
    return candidate if address.is_global else None


class DuckDuckGoSearchBackend(SearchBackend):
    """Optional external search; it contacts one fixed search host and never follows redirects."""

    endpoint = "https://html.duckduckgo.com/html/"

    def __init__(
        self,
        *,
        timeout_seconds: float = 12.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._timeout = timeout_seconds
        self._client = client

    async def search(self, query: str, limit: int) -> list[ResearchSource]:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=self._timeout,
            follow_redirects=False,
            headers={"User-Agent": "STATIC-Research/1.0"},
        )
        try:
            response = await client.get(self.endpoint, params={"q": query})
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError("The configured web search service is unavailable.") from exc
        finally:
            if owns_client:
                await client.aclose()

        parser = _DuckDuckGoParser()
        parser.feed(response.text)
        sources: list[ResearchSource] = []
        for item in parser.results:
            raw_url = item.get("url", "")
            if raw_url.startswith("//duckduckgo.com/l/"):
                raw_url = parse_qs(urlsplit(raw_url).query).get("uddg", [""])[0]
            safe_url = _safe_public_https_url(raw_url)
            title = " ".join(item.get("title", "").split())
            snippet = " ".join(item.get("snippet", "").split())
            if safe_url and title:
                sources.append(
                    ResearchSource(
                        source_type="web",
                        title=title[:500],
                        uri=safe_url[:2048],
                        snippet=snippet[:4000],
                    )
                )
            if len(sources) >= limit:
                break
        return sources


class WebHunter:
    def __init__(self, backend: SearchBackend) -> None:
        self._backend = backend

    async def search(self, query: str, limit: int) -> list[ResearchSource]:
        return await self._backend.search(query, limit)


def _is_reparse_point(path: Path) -> bool:
    """Reject symlinks and Windows junction/reparse points without following them."""
    try:
        details = path.lstat()
    except OSError:
        return True
    attributes = getattr(details, "st_file_attributes", 0)
    reparse_attribute = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return path.is_symlink() or bool(attributes & reparse_attribute)


class FileHunter:
    """Search text files under explicitly configured roots without following links."""

    ALLOWED_SUFFIXES = {".txt", ".md", ".rst", ".py", ".json", ".toml", ".yaml", ".yml", ".csv"}

    def __init__(
        self,
        roots: Iterable[str | Path],
        *,
        max_files: int = 100,
        max_file_bytes: int = 256_000,
        max_depth: int = 6,
        max_total_bytes: int = 10_000_000,
    ) -> None:
        self._roots = tuple(
            Path(root).expanduser().resolve() for root in roots if str(root).strip()
        )
        self._max_files = max_files
        self._max_file_bytes = max_file_bytes
        self._max_depth = max_depth
        self._max_total_bytes = max_total_bytes

    @property
    def enabled(self) -> bool:
        return any(root.is_dir() for root in self._roots)

    async def search(self, query: str, limit: int) -> list[ResearchSource]:
        return await asyncio.to_thread(self._search_sync, query, limit)

    def _search_sync(self, query: str, limit: int) -> list[ResearchSource]:
        needle = query.casefold().strip()
        found: list[ResearchSource] = []
        visited = 0
        total_bytes = 0
        for root_index, root in enumerate(self._roots, start=1):
            if not root.is_dir():
                continue
            for current, directories, filenames in os.walk(root, followlinks=False):
                current_path = Path(current)
                depth = len(current_path.relative_to(root).parts)
                directories[:] = [
                    name
                    for name in directories
                    if depth < self._max_depth and not _is_reparse_point(current_path / name)
                ]
                for filename in filenames:
                    path = current_path / filename
                    if path.suffix.lower() not in self.ALLOWED_SUFFIXES or _is_reparse_point(path):
                        continue
                    visited += 1
                    if visited > self._max_files:
                        return found
                    try:
                        resolved = path.resolve(strict=True)
                        resolved.relative_to(root)
                        size = resolved.stat().st_size
                        if not resolved.is_file() or size > self._max_file_bytes:
                            continue
                        total_bytes += size
                        if total_bytes > self._max_total_bytes:
                            return found
                        content = resolved.read_text(encoding="utf-8", errors="replace")
                    except (OSError, RuntimeError, ValueError):
                        continue
                    lines = content.splitlines()
                    matches = [line.strip() for line in lines if needle in line.casefold()]
                    if matches:
                        relative = resolved.relative_to(root).as_posix()
                        found.append(
                            ResearchSource(
                                source_type="file",
                                title=relative,
                                uri=f"local-file://root-{root_index}/{relative}",
                                snippet=" … ".join(matches[:3])[:4000],
                            )
                        )
                    if len(found) >= limit:
                        return found
        return found
