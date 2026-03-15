"""Shared ProjectContext dataclass used across all agents."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ProjectContext:
    """
    Central context object passed through the agent pipeline.

    Each agent reads from and writes to this context, building up
    the full picture of the project and the README being generated.
    """

    # --- Input ---
    raw_input: str = ""
    """The original user-supplied input (description, GitHub URL, or file structure)."""

    # --- Analyzer outputs ---
    project_type: str = ""
    """Detected project type: web app, CLI tool, library, ML model, API, etc."""

    tech_stack: list[str] = field(default_factory=list)
    """List of technologies, frameworks, and languages detected."""

    main_purpose: str = ""
    """A concise one-sentence description of what the project does."""

    key_features: list[str] = field(default_factory=list)
    """Bullet-point list of the project's main features."""

    has_existing_readme: bool = False
    """Whether the project already has a README (detected from input)."""

    # --- Planner outputs ---
    planned_sections: list[dict[str, Any]] = field(default_factory=list)
    """
    Ordered list of README sections to write.
    Each dict has:
      - name: str          (e.g. "Installation")
      - content_hints: str (guidance for the writer)
    """

    # --- Writer outputs ---
    generated_sections: dict[str, str] = field(default_factory=dict)
    """Maps section_name -> markdown content written by the Writer agent."""

    # --- Critic outputs ---
    review_notes: list[str] = field(default_factory=list)
    """Suggestions, warnings, and improvement notes from the Critic agent."""

    overall_score: int = 0
    """Critic's quality score for the final README (1-10)."""

    missing_sections: list[str] = field(default_factory=list)
    """Sections the Critic thinks are absent but should be present."""

    weak_sections: list[str] = field(default_factory=list)
    """Sections that exist but are considered thin or inadequate."""

    # --- Feedback loop ---
    revision_count: int = 0
    """Number of revision cycles completed by the feedback loop."""

    # --- Final output ---
    final_readme: str = ""
    """The fully assembled README.md content."""

    def to_analyzer_summary(self) -> dict[str, Any]:
        """Return a dict summarising what the Analyzer produced."""
        return {
            "project_type": self.project_type,
            "tech_stack": self.tech_stack,
            "main_purpose": self.main_purpose,
            "key_features": self.key_features,
            "has_existing_readme": self.has_existing_readme,
        }

    def to_planner_summary(self) -> dict[str, Any]:
        """Return a dict summarising what the Planner produced."""
        return {
            "planned_sections": self.planned_sections,
        }

    def to_review_summary(self) -> dict[str, Any]:
        """Return a dict summarising the Critic's review."""
        return {
            "overall_score": self.overall_score,
            "missing_sections": self.missing_sections,
            "weak_sections": self.weak_sections,
            "review_notes": self.review_notes,
        }
