"""Tests for the Critic agent."""

import json
from unittest.mock import MagicMock

import pytest

from agents.critic import CriticAgent
from core.context import ProjectContext


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_llm(response: str) -> MagicMock:
    mock = MagicMock()
    mock.complete.return_value = response
    return mock


def make_context(readme: str = "# My Project\n\nSome content.") -> ProjectContext:
    ctx = ProjectContext(
        raw_input="A web app",
        project_type="web app",
        tech_stack=["Python", "FastAPI"],
        main_purpose="A demo web application.",
        key_features=["REST API", "Dashboard"],
        final_readme=readme,
    )
    return ctx


VALID_REVIEW = {
    "overall_score": 7,
    "missing_sections": ["Contributing"],
    "weak_sections": [
        {"section": "Installation", "reason": "No exact commands shown."}
    ],
    "suggestions": [
        "Add a concrete usage example with expected output.",
        "Include environment variable documentation.",
    ],
}

VALID_RESPONSE = json.dumps(VALID_REVIEW)


# ---------------------------------------------------------------------------
# Happy-path tests
# ---------------------------------------------------------------------------


def test_critic_sets_overall_score() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert result.overall_score == 7


def test_critic_sets_missing_sections() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert "Contributing" in result.missing_sections


def test_critic_sets_weak_sections() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert len(result.weak_sections) == 1
    assert "Installation" in result.weak_sections[0]
    assert "No exact commands" in result.weak_sections[0]


def test_critic_sets_review_notes_from_suggestions() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert any("usage example" in note.lower() for note in result.review_notes)


def test_critic_includes_weak_section_notes_in_review_notes() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    # review_notes should include both suggestions AND weak section summaries
    combined = " ".join(result.review_notes).lower()
    assert "installation" in combined


# ---------------------------------------------------------------------------
# Markdown fence stripping
# ---------------------------------------------------------------------------


def test_critic_strips_markdown_fences() -> None:
    fenced = f"```json\n{VALID_RESPONSE}\n```"
    llm = make_llm(fenced)
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert result.overall_score == 7


# ---------------------------------------------------------------------------
# Edge cases — weak_sections as list of strings
# ---------------------------------------------------------------------------


def test_critic_handles_weak_sections_as_strings() -> None:
    review = {
        "overall_score": 5,
        "missing_sections": [],
        "weak_sections": ["Installation", "Usage"],
        "suggestions": ["Add more examples."],
    }
    llm = make_llm(json.dumps(review))
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert "Installation" in result.weak_sections
    assert "Usage" in result.weak_sections


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


def test_critic_handles_empty_readme() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = CriticAgent(llm_client=llm)
    ctx = make_context(readme="")

    result = agent.run(ctx)

    llm.complete.assert_not_called()
    assert len(result.review_notes) > 0
    assert "skipped" in result.review_notes[0].lower()


def test_critic_handles_llm_failure() -> None:
    mock = MagicMock()
    mock.complete.side_effect = RuntimeError("API down")
    agent = CriticAgent(llm_client=mock)
    ctx = make_context()

    result = agent.run(ctx)

    assert len(result.review_notes) > 0
    assert "failed" in result.review_notes[0].lower()
    assert result.overall_score == 0


def test_critic_handles_invalid_json() -> None:
    llm = make_llm("This is not JSON.")
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert len(result.review_notes) > 0
    assert "unavailable" in result.review_notes[0].lower()


def test_critic_handles_json_array_response() -> None:
    llm = make_llm('["unexpected", "array"]')
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert result.overall_score == 0


def test_critic_handles_missing_fields_gracefully() -> None:
    """Partial JSON response (missing some fields) should not crash."""
    partial = json.dumps({"overall_score": 6})
    llm = make_llm(partial)
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert result.overall_score == 6
    assert result.missing_sections == []
    assert result.weak_sections == []


# ---------------------------------------------------------------------------
# LLM interaction
# ---------------------------------------------------------------------------


def test_critic_calls_llm_once() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = CriticAgent(llm_client=llm)
    ctx = make_context()

    agent.run(ctx)

    llm.complete.assert_called_once()


def test_critic_passes_readme_to_llm() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = CriticAgent(llm_client=llm)
    readme = "# Special README\n\nUnique content here."
    ctx = make_context(readme=readme)

    agent.run(ctx)

    call_kwargs = llm.complete.call_args
    user_prompt = call_kwargs[1].get("user_prompt") or call_kwargs[0][1]
    assert "Special README" in user_prompt
