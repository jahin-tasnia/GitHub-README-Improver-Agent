"""Tests for the Analyzer agent."""

import json
from unittest.mock import MagicMock

import pytest

from agents.analyzer import AnalyzerAgent
from core.context import ProjectContext


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def make_llm(response: str) -> MagicMock:
    """Return a mock LLMClient whose .complete() returns *response*."""
    mock = MagicMock()
    mock.complete.return_value = response
    return mock


VALID_RESPONSE = json.dumps(
    {
        "project_type": "REST API",
        "tech_stack": ["Python 3.11", "FastAPI", "PostgreSQL"],
        "main_purpose": "A task management API for teams.",
        "key_features": [
            "CRUD operations for tasks",
            "JWT authentication",
            "Role-based access control",
        ],
        "has_existing_readme": False,
    }
)


# ---------------------------------------------------------------------------
# Happy-path tests
# ---------------------------------------------------------------------------


def test_analyzer_populates_project_type() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="A task management REST API built with FastAPI.")

    result = agent.run(ctx)

    assert result.project_type == "REST API"


def test_analyzer_populates_tech_stack() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="FastAPI + PostgreSQL task API")

    result = agent.run(ctx)

    assert "Python 3.11" in result.tech_stack
    assert "FastAPI" in result.tech_stack
    assert "PostgreSQL" in result.tech_stack


def test_analyzer_populates_main_purpose() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="...")

    result = agent.run(ctx)

    assert result.main_purpose == "A task management API for teams."


def test_analyzer_populates_key_features() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="...")

    result = agent.run(ctx)

    assert len(result.key_features) == 3
    assert "CRUD operations for tasks" in result.key_features


def test_analyzer_has_existing_readme_false() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="...")

    result = agent.run(ctx)

    assert result.has_existing_readme is False


def test_analyzer_has_existing_readme_true() -> None:
    response = json.dumps(
        {
            "project_type": "CLI tool",
            "tech_stack": ["Go"],
            "main_purpose": "A CLI for managing dotfiles.",
            "key_features": ["Symlink management"],
            "has_existing_readme": True,
        }
    )
    llm = make_llm(response)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="...")

    result = agent.run(ctx)

    assert result.has_existing_readme is True


# ---------------------------------------------------------------------------
# Markdown fence stripping
# ---------------------------------------------------------------------------


def test_analyzer_strips_markdown_fences() -> None:
    """The model sometimes wraps JSON in ```json ... ``` fences."""
    fenced = f"```json\n{VALID_RESPONSE}\n```"
    llm = make_llm(fenced)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="some project")

    result = agent.run(ctx)

    assert result.project_type == "REST API"


def test_analyzer_strips_plain_fences() -> None:
    fenced = f"```\n{VALID_RESPONSE}\n```"
    llm = make_llm(fenced)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="some project")

    result = agent.run(ctx)

    assert result.project_type == "REST API"


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


def test_analyzer_returns_context_on_llm_failure() -> None:
    """Agent must not raise; it returns unchanged context on LLM error."""
    mock = MagicMock()
    mock.complete.side_effect = RuntimeError("API timeout")
    agent = AnalyzerAgent(llm_client=mock)
    ctx = ProjectContext(raw_input="something")

    result = agent.run(ctx)

    assert result.project_type == ""
    assert result.tech_stack == []


def test_analyzer_returns_context_on_invalid_json() -> None:
    llm = make_llm("This is not JSON at all.")
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="something")

    result = agent.run(ctx)

    assert result.project_type == ""


def test_analyzer_returns_context_on_json_array() -> None:
    """The model returning a JSON array instead of object should not crash."""
    llm = make_llm('["unexpected", "array"]')
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="something")

    result = agent.run(ctx)

    assert result.project_type == ""


def test_analyzer_skips_empty_input() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="   ")

    result = agent.run(ctx)

    # LLM should not have been called
    llm.complete.assert_not_called()
    assert result.project_type == ""


# ---------------------------------------------------------------------------
# LLM is called exactly once
# ---------------------------------------------------------------------------


def test_analyzer_calls_llm_once() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = AnalyzerAgent(llm_client=llm)
    ctx = ProjectContext(raw_input="A web app built with React.")

    agent.run(ctx)

    llm.complete.assert_called_once()


def test_analyzer_passes_raw_input_to_llm() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = AnalyzerAgent(llm_client=llm)
    raw = "My awesome project description"
    ctx = ProjectContext(raw_input=raw)

    agent.run(ctx)

    _, kwargs = llm.complete.call_args
    user_prompt = kwargs.get("user_prompt") or llm.complete.call_args[0][1]
    assert raw in user_prompt
