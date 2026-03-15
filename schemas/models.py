"""Pydantic v2 models for API request/response bodies."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------


class GenerateRequest(BaseModel):
    """
    Request body for both /analyze and /generate endpoints.

    Attributes:
        input_type: How the content should be interpreted.
        content:    The actual project information.
    """

    input_type: Literal["description", "github_url", "file_structure"] = Field(
        ...,
        description=(
            "How to interpret the 'content' field: "
            "'description' for a free-text project description, "
            "'github_url' for a GitHub repository URL, "
            "'file_structure' for a directory/file tree listing."
        ),
    )
    content: str = Field(
        ...,
        min_length=1,
        description="The project input. Meaning depends on 'input_type'.",
    )

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("'content' must not be blank.")
        return v


# ---------------------------------------------------------------------------
# Analyze response
# ---------------------------------------------------------------------------


class AnalyzeResponse(BaseModel):
    """
    Response body for the /analyze endpoint.

    Contains the structured project analysis produced by the Analyzer agent.
    """

    project_type: str = Field(
        ..., description="Detected project type (e.g. 'REST API', 'CLI tool')."
    )
    tech_stack: list[str] = Field(
        default_factory=list,
        description="Technologies, frameworks, and languages detected.",
    )
    main_purpose: str = Field(
        ..., description="One-sentence summary of what the project does."
    )
    key_features: list[str] = Field(
        default_factory=list,
        description="List of the project's main features.",
    )
    has_existing_readme: bool = Field(
        default=False,
        description="Whether an existing README was detected in the input.",
    )


# ---------------------------------------------------------------------------
# Generate response
# ---------------------------------------------------------------------------


class GenerateResponse(BaseModel):
    """
    Response body for the /generate endpoint.

    Contains the full pipeline output: analysis, README, and review.
    """

    # Analysis fields (mirrors AnalyzeResponse)
    project_type: str = Field(default="")
    tech_stack: list[str] = Field(default_factory=list)
    main_purpose: str = Field(default="")
    key_features: list[str] = Field(default_factory=list)

    # Planner output
    planned_sections: list[dict] = Field(
        default_factory=list,
        description="Ordered list of sections that were planned.",
    )

    # Writer output
    final_readme: str = Field(
        ...,
        description="The fully generated README.md content in Markdown.",
    )

    # Critic output
    overall_score: int = Field(
        default=0,
        ge=0,
        le=10,
        description="Quality score assigned by the Critic agent (0 = not reviewed).",
    )
    missing_sections: list[str] = Field(
        default_factory=list,
        description="Sections the Critic thinks are absent.",
    )
    weak_sections: list[str] = Field(
        default_factory=list,
        description="Sections that exist but are considered inadequate.",
    )
    review_notes: list[str] = Field(
        default_factory=list,
        description="Prioritised improvement suggestions from the Critic.",
    )

    # Feedback loop metadata
    revision_count: int = Field(
        default=0,
        description="Number of revision cycles the feedback loop performed.",
    )
