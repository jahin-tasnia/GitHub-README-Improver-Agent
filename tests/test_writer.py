"""Tests for the Writer agent."""

from unittest.mock import MagicMock, call

import pytest

from agents.writer import WriterAgent
from core.context import ProjectContext


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_llm(responses: list[str] | None = None, single: str = "") -> MagicMock:
    mock = MagicMock()
    if responses is not None:
        mock.complete.side_effect = responses
    else:
        mock.complete.return_value = single
    return mock


def make_context_with_sections(sections: list[dict]) -> ProjectContext:
    ctx = ProjectContext(
        raw_input="A web app",
        project_type="web app",
        tech_stack=["Python", "FastAPI"],
        main_purpose="A web application for managing projects.",
        key_features=["Dashboard", "REST API"],
        planned_sections=sections,
    )
    return ctx


TWO_SECTIONS = [
    {"name": "Overview", "content_hints": "Describe what it is."},
    {"name": "Installation", "content_hints": "Show pip install steps."},
]


# ---------------------------------------------------------------------------
# Happy-path tests
# ---------------------------------------------------------------------------


def test_writer_writes_all_sections() -> None:
    llm = make_llm(responses=["Overview content here.", "Installation content here."])
    agent = WriterAgent(llm_client=llm)
    ctx = make_context_with_sections(TWO_SECTIONS)

    result = agent.run(ctx)

    assert "Overview" in result.generated_sections
    assert "Installation" in result.generated_sections


def test_writer_calls_llm_once_per_section() -> None:
    llm = make_llm(responses=["content 1", "content 2"])
    agent = WriterAgent(llm_client=llm)
    ctx = make_context_with_sections(TWO_SECTIONS)

    agent.run(ctx)

    assert llm.complete.call_count == 2


def test_writer_assembles_final_readme() -> None:
    llm = make_llm(responses=["Overview body.", "Installation body."])
    agent = WriterAgent(llm_client=llm)
    ctx = make_context_with_sections(TWO_SECTIONS)

    result = agent.run(ctx)

    assert result.final_readme != ""
    assert "Overview body." in result.final_readme
    assert "Installation body." in result.final_readme


def test_writer_uses_h1_for_overview() -> None:
    llm = make_llm(responses=["Overview content."])
    agent = WriterAgent(llm_client=llm)
    ctx = make_context_with_sections([
        {"name": "Overview", "content_hints": "Describe it."}
    ])

    result = agent.run(ctx)

    assert result.final_readme.startswith("#")
    # Should be H1 (single #), not H2
    assert not result.final_readme.startswith("##")


def test_writer_uses_h2_for_non_overview_sections() -> None:
    llm = make_llm(responses=["Install steps here."])
    agent = WriterAgent(llm_client=llm)
    ctx = make_context_with_sections([
        {"name": "Installation", "content_hints": "Show steps."}
    ])

    result = agent.run(ctx)

    assert "## Installation" in result.final_readme


def test_writer_stores_section_content_in_context() -> None:
    llm = make_llm(responses=["Detailed overview content."])
    agent = WriterAgent(llm_client=llm)
    ctx = make_context_with_sections([
        {"name": "Overview", "content_hints": "..."}
    ])

    result = agent.run(ctx)

    assert result.generated_sections["Overview"] == "Detailed overview content."


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


def test_writer_handles_empty_planned_sections() -> None:
    llm = make_llm(single="should not be called")
    agent = WriterAgent(llm_client=llm)
    ctx = make_context_with_sections([])

    result = agent.run(ctx)

    llm.complete.assert_not_called()
    assert result.final_readme == ""
    assert result.generated_sections == {}


def test_writer_handles_llm_failure_gracefully() -> None:
    """A failing LLM call for one section should not crash the whole pipeline."""
    mock = MagicMock()
    mock.complete.side_effect = [
        "Overview content.",
        RuntimeError("LLM timeout"),
        "License content.",
    ]
    agent = WriterAgent(llm_client=mock)
    ctx = make_context_with_sections([
        {"name": "Overview", "content_hints": "..."},
        {"name": "Installation", "content_hints": "..."},
        {"name": "License", "content_hints": "..."},
    ])

    result = agent.run(ctx)

    # Pipeline must not raise
    assert "Overview" in result.generated_sections
    assert "License" in result.generated_sections
    # Failed section should have an error placeholder
    assert "Installation" in result.generated_sections
    assert "could not be generated" in result.generated_sections["Installation"].lower()


def test_writer_strips_whitespace_from_section_content() -> None:
    llm = make_llm(responses=["   Content with whitespace.   "])
    agent = WriterAgent(llm_client=llm)
    ctx = make_context_with_sections([
        {"name": "Overview", "content_hints": "..."}
    ])

    result = agent.run(ctx)

    assert result.generated_sections["Overview"] == "Content with whitespace."


def test_writer_many_sections() -> None:
    section_names = [
        "Overview", "Features", "Installation", "Usage",
        "Configuration", "API Reference", "Contributing", "License",
    ]
    sections = [{"name": n, "content_hints": f"Write the {n} section."} for n in section_names]
    responses = [f"Content for {n}." for n in section_names]

    llm = make_llm(responses=responses)
    agent = WriterAgent(llm_client=llm)
    ctx = make_context_with_sections(sections)

    result = agent.run(ctx)

    assert llm.complete.call_count == len(section_names)
    for name in section_names:
        assert name in result.generated_sections
