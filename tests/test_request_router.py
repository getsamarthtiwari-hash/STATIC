from static_core.request_router import understand_request


def test_understands_coding_request() -> None:
    result = understand_request("Help me debug this Python function")
    assert result.intent == "coding"
    assert result.confidence > 0


def test_empty_request_is_unknown() -> None:
    assert understand_request("  ").intent == "unknown"


def test_classifier_does_not_claim_certainty() -> None:
    assert understand_request("hello there").confidence < 0.5
