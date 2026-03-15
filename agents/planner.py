"""Planner Agent — decides which README sections to write and in what order."""

import json
import logging
from typing import Any

from core.context import ProjectContext
from core.llm_client import LLMClient
from prompts.planner_prompt import SYSTEM_PROMPT, build_planner_prompt

logger = logging.getLogger(__name__)


class PlannerAgent:
    """
    Second agent in the pipeline.

    Reads the analyzer's output from the ProjectContext and populates:
    - planned_sections: ordered list of {name, content_hints} dicts
    """

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm = llm_client

    def run(self, context: ProjectContext) -> ProjectContext:
        """
        Plan the README structure and update the context.

        Args:
            context: A ProjectContext with analyzer fields populated.

        Returns:
            The same context object with ``planned_sections`` filled in.
            On any error the context is returned with a minimal default plan.
        """
        logger.info("PlannerAgent: starting section planning.")

        analyzer_json = context.to_analyzer_summary()

        if not context.project_type:
            logger.warning("PlannerAgent: project_type is empty — analysis may have failed.")

        user_prompt = build_planner_prompt(analyzer_json)

        try:
            raw_response = self._llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
            )
        except RuntimeError as exc:
            logger.error("PlannerAgent: LLM call failed: %s — using default plan.", exc)
            context.planned_sections = self._default_sections()
            return context

        parsed = self._parse_response(raw_response)
        if parsed is None:
            logger.error("PlannerAgent: could not parse response — using default plan.")
            context.planned_sections = self._default_sections()
            return context

        # Validate and normalise sections
        valid_sections: list[dict[str, Any]] = []
        for item in parsed:
            if isinstance(item, dict) and "name" in item and "content_hints" in item:
                valid_sections.append(
                    {
                        "name": str(item["name"]).strip(),
                        "content_hints": str(item["content_hints"]).strip(),
                    }
                )
            else:
                logger.warning("PlannerAgent: ignoring malformed section entry: %r", item)

        if not valid_sections:
            logger.error("PlannerAgent: no valid sections parsed — using default plan.")
            context.planned_sections = self._default_sections()
            return context

        context.planned_sections = valid_sections
        logger.info("PlannerAgent: planned %d sections.", len(valid_sections))
        for s in valid_sections:
            logger.debug("  - %s", s["name"])

        return context

    def _parse_response(self, raw: str) -> list[dict[str, Any]] | None:
        """Safely parse the LLM response as a JSON array."""
        text = raw.strip()

        # Strip markdown fences if present
        if text.startswith("```"):
            lines = text.splitlines()
            lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        try:
            data = json.loads(text)
            if not isinstance(data, list):
                logger.error("PlannerAgent: expected a JSON array, got %s", type(data))
                return None
            return data
        except json.JSONDecodeError as exc:
            logger.error("PlannerAgent: JSON decode error: %s | raw=%r", exc, raw[:300])
            return None

    @staticmethod
    def _default_sections() -> list[dict[str, Any]]:
        """Fallback plan used when the LLM response cannot be parsed."""
        return [
            {
                "name": "Overview",
                "content_hints": (
                    "Describe what the project is, what problem it solves, "
                    "and who it is for. Include a one-liner tagline."
                ),
            },
            {
                "name": "Features",
                "content_hints": "List the main features as bullet points.",
            },
            {
                "name": "Installation",
                "content_hints": (
                    "Provide step-by-step installation instructions with "
                    "exact shell commands."
                ),
            },
            {
                "name": "Usage",
                "content_hints": "Show how to run and use the project with examples.",
            },
            {
                "name": "Contributing",
                "content_hints": "Explain how to contribute: fork, branch, PR process.",
            },
            {
                "name": "License",
                "content_hints": "State the license type.",
            },
        ]
