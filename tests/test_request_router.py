from static_core.request_router import understand_request


def test_understands_coding_request() -> None:
    result = understand_request("Help me debug this Python function")
    assert result.intent == "coding"
    assert result.confidence == 0.75


def test_empty_request_is_unknown() -> None:
    result = understand_request("  \n  ")
    assert result.intent == "unknown"
    assert result.confidence == 0.0


def test_classifier_does_not_claim_certainty() -> None:
    result = understand_request("hello there")
    assert result.intent == "conversation"
    assert result.confidence < 0.5


def test_matches_whole_words_not_incidental_substrings() -> None:
    assert understand_request("The codec is efficient").intent == "conversation"


def test_normalizes_whitespace_and_case() -> None:
    assert understand_request("  PLEASE   SUMMARIZE this  ").intent == "summarization"


def test_summary_intent_takes_precedence_over_question_wording() -> None:
    assert understand_request("Can you summarize this report?").intent == "summarization"


def test_coding_intent_is_detected_from_a_direct_request() -> None:
    assert understand_request("Please review this function").intent == "coding"


def test_planning_intent_is_detected() -> None:
    assert understand_request("Create a roadmap for the next release").intent == "planning"


def test_question_intent_is_detected() -> None:
    assert understand_request("Why does DNS use caching?").intent == "question"


def test_question_about_coding_is_classified_as_coding() -> None:
    assert understand_request("How do I debug this Python function?").intent == "coding"


def test_rationale_does_not_echo_user_input() -> None:
    result = understand_request("My private project name is Falcon; explain DNS")
    assert "Falcon" not in result.rationale


def test_classifier_remains_advisory_and_has_no_authority_fields() -> None:
    result = understand_request("Plan a project")
    assert result.intent == "planning"
    assert "permission_granted" not in result.model_dump()
    assert "execution_started" not in result.model_dump()
