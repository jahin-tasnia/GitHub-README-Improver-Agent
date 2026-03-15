"""Critic Agent — reviews the generated README and provides feedback."""

import json
import logging
from typing import Any

from core.context import ProjectContext
from core.llm_client import LLMClient
from prompts.critic_prompt import SYSTEM_PROMPT, build_critic_prompt

logger = logging.getLogger(__name__)


class CriticAgent:
    """
    Fourth (final) agent in the pipeline.

    Reviews the assembled README and populates:
    - overall_score
    - missing_sections
    - weak_sections
    - review_notes (combined list of suggestions + weak section reasons)
    """

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm = llm_client

    def run(self, context: ProjectContext) -> ProjectContext:
        """
        Review the final README and update the context with critique.

        Args:
            context: A ProjectContext with ``final_readme`` populated.

        Returns:
            The same context with review fields filled in.
            On any error the context is returned with a warning note.
        """
        logger.info("CriticAgent: starting review.")

        if not context.final_readme.strip():
            logger.warning("CriticAgent: final_readme is empty — skipping review.")
            context.review_notes = ["Review skipped: README content is empty."]
            return context

        project_summary = json.dumps(context.to_analyzer_summary(), indent=2)

        user_prompt = build_critic_prompt(
            readme_content=context.final_readme,
            project_summary=project_summary,
        )

        try:
            raw_response = self._llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
            )
        except RuntimeError as exc:
            logger.error("CriticAgent: LLM call failed: %s", exc)
            context.review_notes = [f"Review failed due to LLM error: {exc}"]
            return context

        parsed = self._parse_response(raw_response)
        if parsed is None:
            logger.error("CriticAgent: could not parse response — review unavailable.")
            context.review_notes = ["Review unavailable: could not parse LLM response."]
            return context

        context.overall_score = int(parsed.get("overall_score", 0))
        context.missing_sections = self._extract_string_list(
            parsed.get("missing_sections", []), "missing_sections"
        )

        # weak_sections can be list[str] or list[{section, reason}]
        weak_raw = parsed.get("weak_sections", [])
        context.weak_sections = self._extract_weak_sections(weak_raw)

        # Merge suggestions + weak section details into review_notes
        suggestions = self._extract_string_list(
            parsed.get("suggestions", []), "suggestions"
        )
        weak_notes = [
            f"Weak section — '{w}'" for w in context.weak_sections
        ]
        context.review_notes = suggestions + weak_notes

        logger.info(
            "CriticAgent: score=%d | missing=%d | weak=%d | suggestions=%d",
            context.overall_score,
            len(context.missing_sections),
            len(context.weak_sections),
            len(suggestions),
        )
        return context

    def _parse_response(self, raw: str) -> dict[str, Any] | None:
        """Safely parse the LLM response as a JSON object."""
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
            if not isinstance(data, dict):
                logger.error("CriticAgent: expected JSON object, got %s", type(data))
                return None
            return data
        except json.JSONDecodeError as exc:
            logger.error("CriticAgent: JSON decode error: %s | raw=%r", exc, raw[:300])
            return None

    @staticmethod
    def _extract_string_list(value: Any, field_name: str) -> list[str]:
        """Convert a raw JSON value to a list of strings safely."""
        if not isinstance(value, list):
            logger.warning("CriticAgent: field '%s' is not a list: %r", field_name, value)
            return []
        result: list[str] = []
        for item in value:
            if isinstance(item, str):
                result.append(item)
            else:
                result.append(str(item))
        return result

    @staticmethod
    def _extract_weak_sections(value: Any) -> list[str]:
        """
        Normalise weak_sections to a flat list of strings.

        The LLM may return either:
        - list[str]
        - list[{section: str, reason: str}]
        """
        if not isinstance(value, list):
            return []
        result: list[str] = []
        for item in value:
            if isinstance(item, str):
                result.append(item)
            elif isinstance(item, dict):
                section = item.get("section", "")
                reason = item.get("reason", "")
                if section and reason:
                    result.append(f"{section}: {reason}")
                elif section:
                    result.append(section)
        return result
