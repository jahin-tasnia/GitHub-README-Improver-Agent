"""Tests for the Planner agent."""

import json
from unittest.mock import MagicMock

import pytest

from agents.planner import PlannerAgent
from core.context import ProjectContext


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_llm(response: str) -> MagicMock:
    mock = MagicMock()
    mock.complete.return_value = response
    return mock


def make_context(**kwargs) -> ProjectContext:
    defaults = dict(
        raw_input="A REST API for managing tasks.",
        project_type="REST API",
        tech_stack=["Python 3.11", "FastAPI"],
        main_purpose="Manage team tasks via a REST API.",
        key_features=["CRUD tasks", "JWT auth"],
    )
    defaults.update(kwargs)
    return ProjectContext(**defaults)


VALID_SECTIONS = [
    {
        "name": "Overview",
        "content_hints": "Describe the project purpose and audience.",
    },
    {
        "name": "Installation",
        "content_hints": "Show pip install and environment setup steps.",
    },
    {
        "name": "Usage",
        "content_hints": "Show example API requests with curl.",
    },
    {
        "name": "API Reference",
        "content_hints": "List all endpoints with method, path, and description.",
    },
    {
        "name": "Contributing",
        "content_hints": "Explain fork, branch, and PR workflow.",
    },
    {
        "name": "License",
        "content_hints": "State MIT license.",
    },
]

VALID_RESPONSE = json.dumps(VALID_SECTIONS)


# ---------------------------------------------------------------------------
# Happy-path tests
# ---------------------------------------------------------------------------


def test_planner_populates_planned_sections() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = PlannerAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert len(result.planned_sections) == 6


def test_planner_preserves_section_names() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = PlannerAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    names = [s["name"] for s in result.planned_sections]
    assert "Overview" in names
    assert "Installation" in names
    assert "License" in names


def test_planner_preserves_content_hints() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = PlannerAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    overview = next(s for s in result.planned_sections if s["name"] == "Overview")
    assert "purpose" in overview["content_hints"].lower()


def test_planner_strips_markdown_fences() -> None:
    fenced = f"```json\n{VALID_RESPONSE}\n```"
    llm = make_llm(fenced)
    agent = PlannerAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert len(result.planned_sections) == 6


# ---------------------------------------------------------------------------
# Error handling — default plan fallback
# ---------------------------------------------------------------------------


def test_planner_uses_default_on_llm_failure() -> None:
    mock = MagicMock()
    mock.complete.side_effect = RuntimeError("timeout")
    agent = PlannerAgent(llm_client=mock)
    ctx = make_context()

    result = agent.run(ctx)

    assert len(result.planned_sections) > 0
    names = [s["name"] for s in result.planned_sections]
    assert "Overview" in names
    assert "Installation" in names


def test_planner_uses_default_on_invalid_json() -> None:
    llm = make_llm("not json at all")
    agent = PlannerAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert len(result.planned_sections) > 0


def test_planner_uses_default_on_json_object_not_array() -> None:
    llm = make_llm('{"unexpected": "object"}')
    agent = PlannerAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert len(result.planned_sections) > 0


def test_planner_skips_malformed_entries() -> None:
    """Sections missing required keys should be silently dropped."""
    mixed = json.dumps(
        [
            {"name": "Overview", "content_hints": "Describe the project."},
            {"bad_field": "no name or hints"},
            {"name": "License", "content_hints": "MIT license."},
        ]
    )
    llm = make_llm(mixed)
    agent = PlannerAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    assert len(result.planned_sections) == 2
    names = [s["name"] for s in result.planned_sections]
    assert "Overview" in names
    assert "License" in names


def test_planner_uses_default_when_all_entries_malformed() -> None:
    bad = json.dumps([{"bad": 1}, {"also_bad": 2}])
    llm = make_llm(bad)
    agent = PlannerAgent(llm_client=llm)
    ctx = make_context()

    result = agent.run(ctx)

    # Falls back to default plan
    assert len(result.planned_sections) > 0


# ---------------------------------------------------------------------------
# LLM interaction
# ---------------------------------------------------------------------------


def test_planner_calls_llm_once() -> None:
    llm = make_llm(VALID_RESPONSE)
    agent = PlannerAgent(llm_client=llm)

    agent.run(make_context())

    llm.complete.assert_called_once()
