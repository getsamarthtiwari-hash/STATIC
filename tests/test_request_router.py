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


def test_extracts_explicit_file_path_without_accessing_it() -> None:
    result = understand_request(r"Read C:\Projects\STATIC\README.md")
    assert any(
        entity.kind == "file_path" and entity.value.endswith("README.md")
        for entity in result.entities
    )
    assert result.needs_clarification is False


def test_extracts_quoted_target_and_application_name() -> None:
    result = understand_request('Open "Quarterly report" in Excel')
    assert any(
        entity.kind == "quoted_target" and entity.value == "Quarterly report"
        for entity in result.entities
    )
    assert any(
        entity.kind == "application" and entity.value.casefold() == "excel"
        for entity in result.entities
    )


def test_extracts_explicit_constraints() -> None:
    result = understand_request("Summarize this in JSON under 200 words by Friday")
    assert "in JSON" in result.constraints
    assert "under 200 words" in result.constraints
    assert "by Friday" in result.constraints


def test_flags_unresolved_target_and_asks_one_question() -> None:
    result = understand_request("Open that file")
    assert result.needs_clarification is True
    assert "the specific target" in result.missing_information
    assert result.clarifying_question


def test_flags_conflicting_constraints() -> None:
    result = understand_request("Make it shorter but keep every word unchanged")
    assert result.needs_clarification is True
    assert "which requirement should take priority" in result.missing_information


def test_clear_request_does_not_require_clarification() -> None:
    result = understand_request("Explain how DNS works")
    assert result.needs_clarification is False


def test_entity_extraction_is_explicit_and_deduplicated() -> None:
    result = understand_request('Open "Notes" and then open "Notes"')
    matches = [entity for entity in result.entities if entity.kind == "quoted_target"]
    assert len(matches) == 1
    assert matches[0].source == "explicit_user_text"


def test_extraction_does_not_grant_authority_or_access_files() -> None:
    result = understand_request(r"Delete C:\Temp\draft.txt")
    assert any(entity.kind == "file_path" for entity in result.entities)
    assert result.needs_clarification is False
    assert "permission_granted" not in result.model_dump()
    assert "execution_started" not in result.model_dump()
