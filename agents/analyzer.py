"""Analyzer Agent — detects project type, tech stack, and purpose."""

import json
import logging
from typing import Any

from core.context import ProjectContext
from core.llm_client import LLMClient
from prompts.analyzer_prompt import SYSTEM_PROMPT, build_analyzer_prompt

logger = logging.getLogger(__name__)


class AnalyzerAgent:
    """
    First agent in the pipeline.

    Reads the raw user input and populates the ProjectContext with:
    - project_type
    - tech_stack
    - main_purpose
    - key_features
    - has_existing_readme
    """

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm = llm_client

    def run(self, context: ProjectContext) -> ProjectContext:
        """
        Analyse the raw input and update the context.

        Args:
            context: A ProjectContext with ``raw_input`` populated.

        Returns:
            The same context object with analyzer fields filled in.
            On any error the context is returned unchanged (fields stay empty).
        """
        logger.info("AnalyzerAgent: starting analysis.")

        if not context.raw_input.strip():
            logger.warning("AnalyzerAgent: raw_input is empty — skipping.")
            return context

        user_prompt = build_analyzer_prompt(context.raw_input)

        try:
            raw_response = self._llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
            )
        except RuntimeError as exc:
            logger.error("AnalyzerAgent: LLM call failed: %s", exc)
            return context

        parsed = self._parse_response(raw_response)
        if parsed is None:
            logger.error("AnalyzerAgent: could not parse LLM response — skipping update.")
            return context

        context.project_type = parsed.get("project_type", "")
        context.tech_stack = parsed.get("tech_stack", [])
        context.main_purpose = parsed.get("main_purpose", "")
        context.key_features = parsed.get("key_features", [])
        context.has_existing_readme = bool(parsed.get("has_existing_readme", False))

        logger.info(
            "AnalyzerAgent: done. project_type=%r | tech_stack=%s | features=%d",
            context.project_type,
            context.tech_stack,
            len(context.key_features),
        )
        return context

    def _parse_response(self, raw: str) -> dict[str, Any] | None:
        """
        Safely parse the LLM response as JSON.

        The model is instructed to return bare JSON but may occasionally
        wrap it in markdown fences. This method handles both cases.
        """
        text = raw.strip()

        # Strip markdown code fences if present
        if text.startswith("```"):
            lines = text.splitlines()
            # Remove opening fence line (```json or ```)
            lines = lines[1:]
            # Remove closing fence line
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        try:
            data = json.loads(text)
            if not isinstance(data, dict):
                logger.error("AnalyzerAgent: expected a JSON object, got %s", type(data))
                return None
            return data
        except json.JSONDecodeError as exc:
            logger.error("AnalyzerAgent: JSON decode error: %s | raw=%r", exc, raw[:300])
            return None
