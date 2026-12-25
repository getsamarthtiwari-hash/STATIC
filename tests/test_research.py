import httpx
import pytest

from static_core.research import (
    DuckDuckGoSearchBackend,
    FileHunter,
    ResearchQuery,
    _safe_public_https_url,
)


@pytest.mark.asyncio
async def test_web_search_parses_and_filters_results():
    body = """
    <a class="result__a" href="https://example.org/article">Example Article</a>
    <div class="result__snippet">A useful source summary.</div>
    <a class="result__a" href="http://unsafe.example/article">Unsafe</a>
    <a class="result__a" href="https://127.0.0.1/private">Private</a>
    """

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "html.duckduckgo.com"
        assert request.url.params["q"] == "STATIC"
        return httpx.Response(200, text=body)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    backend = DuckDuckGoSearchBackend(client=client)
    sources = await backend.search("STATIC", 5)
    await client.aclose()

    assert len(sources) == 1
    assert sources[0].title == "Example Article"
    assert sources[0].uri == "https://example.org/article"
    assert sources[0].snippet == "A useful source summary."


def test_public_url_validation_rejects_unsafe_targets():
    assert _safe_public_https_url("https://example.org/a") == "https://example.org/a"
    assert _safe_public_https_url("http://example.org/a") is None
    assert _safe_public_https_url("https://127.0.0.1/a") is None
    assert _safe_public_https_url("https://user:pass@example.org/a") is None


@pytest.mark.asyncio
async def test_file_hunter_searches_only_allowlisted_text(tmp_path):
    (tmp_path / "notes.md").write_text("STATIC research is local-first", encoding="utf-8")
    (tmp_path / "binary.exe").write_bytes(b"STATIC research")
    results = await FileHunter([tmp_path]).search("local-first", 5)
    assert len(results) == 1
    assert results[0].source_type == "file"
    assert "notes.md" in results[0].uri


@pytest.mark.asyncio
async def test_file_hunter_does_not_follow_symlink(tmp_path):
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "secret.md").write_text("needle", encoding="utf-8")
    try:
        (root / "linked").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not permitted on this runner.")
    results = await FileHunter([root]).search("needle", 5)
    assert results == []


def test_research_query_is_bounded():
    with pytest.raises(ValueError):
        ResearchQuery(query="x")
    with pytest.raises(ValueError):
        ResearchQuery(query="valid query", max_results=100)
    with pytest.raises(ValueError):
        ResearchQuery(query="   ")
    with pytest.raises(ValueError):
        ResearchQuery(query="valid query", include_web=False, include_files=False)


@pytest.mark.asyncio
async def test_file_hunter_prunes_windows_reparse_directories_and_files(tmp_path, monkeypatch):
    from static_core import research

    root = tmp_path / "root"
    junction = root / "junction"
    junction.mkdir(parents=True)
    (junction / "hidden.md").write_text("needle", encoding="utf-8")
    (root / "blocked.md").write_text("needle", encoding="utf-8")
    (root / "visible.md").write_text("needle", encoding="utf-8")

    monkeypatch.setattr(
        research,
        "_is_reparse_point",
        lambda path: path.name in {"junction", "blocked.md"},
    )
    results = await FileHunter([root]).search("needle", 5)
    assert [source.title for source in results] == ["visible.md"]
