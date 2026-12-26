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


def test_regenerate_is_available_only_after_a_text_reply():
    from static_core.ui import can_regenerate_reply

    history = [
        {"role": "user", "content": "Explain the local architecture."},
        {"role": "assistant", "content": "It uses a local coordinator."},
    ]
    assert can_regenerate_reply(history)
    assert not can_regenerate_reply(history, last_turn_had_image=True)
    assert not can_regenerate_reply(history[:1])
    assert not can_regenerate_reply(
        [{"role": "assistant", "content": "An orphaned reply."}]
    )
    assert not can_regenerate_reply(
        [
            {"role": "user", "content": "Question"},
            {"role": "user", "content": "Another question"},
        ]
    )


def test_chat_export_is_portable_markdown_and_keeps_message_order():
    from static_core.ui import format_chat_export

    rendered = format_chat_export(
        [
            {"role": "user", "content": "What is STATIC?"},
            {"role": "assistant", "content": "A local-first assistant."},
        ]
    )
    assert rendered.startswith("# STATIC conversation")
    assert rendered.index("## You") < rendered.index("## STATIC")
    assert "What is STATIC?" in rendered
    assert "A local-first assistant." in rendered
    assert rendered.endswith("\n")


def test_chat_export_handles_empty_history():
    from static_core.ui import format_chat_export

    assert format_chat_export([]) == "# STATIC conversation\n"
