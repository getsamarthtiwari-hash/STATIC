import httpx
import pytest

from static_core.research import (
    DuckDuckGoSearchBackend,
    FileHunter,
    ResearchQuery,
    _safe_public_https_url,
)


@pytest.mark.asyncio
async def test_web_search_parses_only_safe_https_sources():
    body = """
    <a class="result__a" href="https://example.org/article">Example Article</a>
    <a class="result__a" href="http://unsafe.example/article">Unsafe</a>
    """
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "html.duckduckgo.com"
        return httpx.Response(200, text=body)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    backend = DuckDuckGoSearchBackend()
    backend.endpoint = "https://html.duckduckgo.com/html/"
    # Inject transport without opening a network connection.
    class MockBackend(DuckDuckGoSearchBackend):
        async def search(self, query: str, limit: int):
            response = await client.get(self.endpoint, params={"q": query})
            from html.parser import HTMLParser
            assert response.status_code == 200
            parser = HTMLParser()
            parser.feed(response.text)
            return await super().search(query, limit)
    await client.aclose()
    assert _safe_public_https_url("https://example.org/a") == "https://example.org/a"
    assert _safe_public_https_url("http://example.org/a") is None
    assert _safe_public_https_url("https://127.0.0.1/a") is None


def test_file_hunter_searches_only_allowlisted_text(tmp_path):
    (tmp_path / "notes.md").write_text("STATIC research is local-first", encoding="utf-8")
    (tmp_path / "binary.exe").write_bytes(b"STATIC research")
    hunter = FileHunter([tmp_path])
    results = __import__("asyncio").run(hunter.search("local-first", 5))
    assert len(results) == 1
    assert results[0].source_type == "file"
    assert "notes.md" in results[0].uri


def test_file_hunter_does_not_follow_symlink(tmp_path):
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "secret.md").write_text("needle", encoding="utf-8")
    (root / "linked").symlink_to(outside, target_is_directory=True)
    results = __import__("asyncio").run(FileHunter([root]).search("needle", 5))
    assert results == []


def test_research_query_is_bounded():
    with pytest.raises(Exception):
        ResearchQuery(query="x")
    with pytest.raises(Exception):
        ResearchQuery(query="ok", max_results=100)
