import io
import json
from urllib.error import HTTPError

import pytest

from static_core.ui import StaticClient, StaticDesktopApp


def test_research_formatter_presents_agent_and_source_details():
    rendered = StaticDesktopApp._format_research(
        {
            "query": "local-first assistant security",
            "agents": [
                {
                    "agent": "web_research",
                    "status": "completed",
                    "summary": "Found 1 web source.",
                    "warnings": [],
                }
            ],
            "sources": [
                {
                    "title": "Security guide",
                    "source_type": "web",
                    "uri": "https://example.org/security",
                    "snippet": "A short evidence excerpt.",
                }
            ],
            "note": "Verify important claims.",
        }
    )
    assert "local-first assistant security" in rendered
    assert "web_research — completed" in rendered
    assert "https://example.org/security" in rendered
    assert "A short evidence excerpt." in rendered


def test_static_client_surfaces_api_error_detail(monkeypatch):
    def fail_request(_request, timeout):
        raise HTTPError(
            "http://127.0.0.1:8765/v1/chat",
            403,
            "Forbidden",
            None,
            io.BytesIO(json.dumps({"detail": "Memory is disabled."}).encode()),
        )

    monkeypatch.setattr("static_core.ui.urlopen", fail_request)
    with pytest.raises(RuntimeError, match="Memory is disabled"):
        StaticClient().request("/v1/assistant/respond", {"messages": []})
