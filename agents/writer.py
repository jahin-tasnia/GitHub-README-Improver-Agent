"""Writer Agent — writes each planned README section using the LLM."""

import logging

from core.context import ProjectContext
from core.llm_client import LLMClient
from prompts.writer_prompt import SYSTEM_PROMPT, build_rewrite_prompt, build_writer_prompt

logger = logging.getLogger(__name__)

# Separator used between sections in the final README
_SECTION_SEPARATOR = "\n\n---\n\n"


class WriterAgent:
    """
    Third agent in the pipeline.

    Iterates through ``context.planned_sections`` and writes each one
    by making an individual LLM call. Populated fields:
    - generated_sections: {section_name: markdown_content}
    - final_readme: assembled Markdown document
    """

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm = llm_client

    def run(self, context: ProjectContext) -> ProjectContext:
        """
        Write all planned sections and assemble the README.

        Args:
            context: A ProjectContext with ``planned_sections`` populated.

        Returns:
            The same context with ``generated_sections`` and
            ``final_readme`` filled in.
        """
        logger.info(
            "WriterAgent: writing %d sections.", len(context.planned_sections)
        )

        if not context.planned_sections:
            logger.warning("WriterAgent: no planned sections — nothing to write.")
            return context

        project_context_dict = {
            "project_type": context.project_type,
            "tech_stack": context.tech_stack,
            "main_purpose": context.main_purpose,
            "key_features": context.key_features,
        }

        for idx, section in enumerate(context.planned_sections, start=1):
            name: str = section.get("name", f"Section {idx}")
            hints: str = section.get("content_hints", "")

            logger.info("WriterAgent: writing section %d/%d — '%s'.", idx, len(context.planned_sections), name)

            content = self._write_section(
                project_context=project_context_dict,
                section_name=name,
                content_hints=hints,
            )
            context.generated_sections[name] = content

        context.final_readme = self._assemble_readme(context)
        logger.info(
            "WriterAgent: README assembled (%d chars).", len(context.final_readme)
        )
        return context

    def rewrite_sections(
        self,
        context: ProjectContext,
        sections_to_rewrite: list[str],
        critic_feedback: list[str],
    ) -> ProjectContext:
        """
        Rewrite only the weak/missing sections identified by the Critic.

        Args:
            context:              ProjectContext with existing generated_sections.
            sections_to_rewrite:  Section names the Critic flagged as weak/missing.
            critic_feedback:      Critic's review_notes to inject into the rewrite prompt.

        Returns:
            Updated context with rewritten sections and a reassembled final_readme.
        """
        if not sections_to_rewrite:
            logger.info("WriterAgent.rewrite_sections: nothing to rewrite.")
            return context

        logger.info(
            "WriterAgent.rewrite_sections: rewriting %d section(s): %s",
            len(sections_to_rewrite),
            sections_to_rewrite,
        )

        project_context_dict = {
            "project_type": context.project_type,
            "tech_stack": context.tech_stack,
            "main_purpose": context.main_purpose,
            "key_features": context.key_features,
        }

        # Build a lookup from section name → content_hints from the original plan
        hints_lookup: dict[str, str] = {
            s.get("name", ""): s.get("content_hints", "")
            for s in context.planned_sections
        }

        for name in sections_to_rewrite:
            hints = hints_lookup.get(name, "")

            # If this is a missing section (not in planned_sections), add it to the plan
            if name not in hints_lookup:
                logger.info("WriterAgent.rewrite_sections: '%s' is a new section — adding to plan.", name)
                context.planned_sections.append({"name": name, "content_hints": ""})

            logger.info("WriterAgent.rewrite_sections: rewriting '%s'.", name)

            user_prompt = build_rewrite_prompt(
                project_context=project_context_dict,
                section_name=name,
                content_hints=hints,
                critic_feedback=critic_feedback,
            )

            try:
                content = self._llm.complete(
                    system_prompt=SYSTEM_PROMPT,
                    user_prompt=user_prompt,
                )
                context.generated_sections[name] = content.strip()
            except RuntimeError as exc:
                logger.error(
                    "WriterAgent.rewrite_sections: LLM call failed for '%s': %s", name, exc
                )
                # Keep the old content on failure

        context.final_readme = self._assemble_readme(context)
        logger.info(
            "WriterAgent.rewrite_sections: README reassembled (%d chars).",
            len(context.final_readme),
        )
        return context

    def _write_section(
        self,
        project_context: dict,
        section_name: str,
        content_hints: str,
    ) -> str:
        """Call the LLM to write a single section. Returns raw markdown."""
        user_prompt = build_writer_prompt(
            project_context=project_context,
            section_name=section_name,
            content_hints=content_hints,
        )

        try:
            content = self._llm.complete(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
            )
            return content.strip()
        except RuntimeError as exc:
            logger.error(
                "WriterAgent: LLM call failed for section '%s': %s", section_name, exc
            )
            return (
                f"_Content for this section could not be generated. "
                f"Error: {exc}_"
            )

    def _assemble_readme(self, context: ProjectContext) -> str:
        """
        Combine all generated sections into a single Markdown document.

        Each section gets an H1 heading derived from its name.
        The "Overview" section is treated specially — it becomes the top-level
        project title block.
        """
        parts: list[str] = []

        # Derive a project title from the main_purpose or fall back to generic
        project_title = self._derive_title(context)

        for section in context.planned_sections:
            name: str = section.get("name", "")
            content: str = context.generated_sections.get(name, "")

            if not content:
                logger.warning("WriterAgent: section '%s' has no content — skipping.", name)
                continue

            if name.lower() == "overview":
                # The Overview section gets the project title as H1
                heading = f"# {project_title}"
            else:
                heading = f"## {name}"

            parts.append(f"{heading}\n\n{content}")

        return _SECTION_SEPARATOR.join(parts)

    @staticmethod
    def _derive_title(context: ProjectContext) -> str:
        """
        Attempt to derive a clean project title.

        Priority:
        1. First few words of main_purpose (up to 5 words, capitalised)
        2. "Project README"
        """
        if context.main_purpose:
            words = context.main_purpose.split()
            # Take up to 5 words and title-case them
            title_words = words[:5]
            title = " ".join(w.capitalize() for w in title_words)
            # Strip trailing punctuation
            title = title.rstrip(".,;:!")
            return title
        return "Project README"
