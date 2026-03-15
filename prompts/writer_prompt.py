"""Prompt builder for the Writer agent."""

import json
from typing import Any


SYSTEM_PROMPT = """\
You are an expert technical writer who specialises in open-source software \
documentation. You write README sections that are clear, concise, \
professional, and immediately useful to developers.

Your writing style:
- Use plain, direct language — avoid marketing fluff and vague superlatives.
- Prefer concrete examples over abstract descriptions.
- Use proper Markdown: headings, code blocks (with language tags), \
  bullet lists, tables where appropriate.
- Every code block must have a language specifier (e.g. ```bash, ```python).
- Do NOT add a top-level H1 heading for the section — the heading will be \
  added by the assembler. Start directly with H2 (##) sub-headings if needed, \
  or with prose/lists.
- Write in second person ("you") when addressing the reader.
- Keep each section focused — do not bleed content from other sections.

You must respond with ONLY the Markdown content for the requested section — \
no preamble, no "Here is the section:", no trailing notes.
"""


def build_writer_prompt(
    project_context: dict[str, Any],
    section_name: str,
    content_hints: str,
) -> str:
    """
    Build the user-turn prompt for writing a single README section.

    Args:
        project_context: Serialisable summary of the ProjectContext.
        section_name:    The name of the section to write (e.g. "Installation").
        content_hints:   Planner's detailed guidance for this section.

    Returns:
        A fully formatted prompt string ready to send to the LLM.
    """
    context_str = json.dumps(project_context, indent=2)

    return f"""\
Write the "{section_name}" section of a README.md for the project described below.

=== PROJECT CONTEXT ===
{context_str}
=== END CONTEXT ===

=== SECTION GUIDANCE ===
Section name  : {section_name}
Content hints : {content_hints}
=== END GUIDANCE ===

Instructions:
1. Write ONLY the Markdown body for the "{section_name}" section.
2. Do NOT include the section's own H1 heading (e.g. "# {section_name}") — \
   it will be added automatically. You may use H2 (##) or H3 (###) for \
   sub-headings within the section if the content warrants it.
3. Follow the content hints precisely — they describe exactly what this \
   section must contain.
4. Use realistic, plausible examples consistent with the tech stack and \
   project type. If you need to show a command, make it accurate for the \
   detected stack.
5. For code blocks, always use a language tag: ```bash, ```python, \
   ```yaml, ```json, ```dockerfile, etc.
6. Aim for completeness without padding — include everything that a developer \
   would genuinely need, nothing more.
7. If the section is "Overview" or the first section, include a compelling \
   one-liner tagline and a brief paragraph explaining what the project is and \
   why it exists.

Output ONLY the Markdown content — nothing else.
"""


def build_rewrite_prompt(
    project_context: dict[str, Any],
    section_name: str,
    content_hints: str,
    critic_feedback: list[str],
) -> str:
    """
    Build the user-turn prompt for REWRITING a weak README section.

    Same as build_writer_prompt but injects the Critic's specific feedback
    so the Writer knows exactly what to fix.

    Args:
        project_context: Serialisable summary of the ProjectContext.
        section_name:    The name of the section to rewrite.
        content_hints:   Planner's original guidance for this section.
        critic_feedback: List of feedback strings from the Critic agent.

    Returns:
        A fully formatted prompt string ready to send to the LLM.
    """
    context_str = json.dumps(project_context, indent=2)
    feedback_str = (
        "\n".join(f"- {note}" for note in critic_feedback)
        if critic_feedback
        else "- Improve overall quality and completeness."
    )

    return f"""\
Rewrite the "{section_name}" section of a README.md for the project described below.
A previous version of this section was reviewed and found to be weak or incomplete.
You MUST address every item in the Critic Feedback below.

=== PROJECT CONTEXT ===
{context_str}
=== END CONTEXT ===

=== SECTION GUIDANCE ===
Section name  : {section_name}
Content hints : {content_hints}
=== END GUIDANCE ===

=== CRITIC FEEDBACK (you must fix these) ===
{feedback_str}
=== END CRITIC FEEDBACK ===

Instructions:
1. Write ONLY the improved Markdown body for the "{section_name}" section.
2. Do NOT include the section's H1 heading — it will be added automatically.
3. Directly address every point in the Critic Feedback — do not ignore any.
4. Use realistic, plausible examples consistent with the tech stack.
5. Every code block must have a language tag: ```bash, ```python, etc.
6. Be more specific and concrete than the previous version.

Output ONLY the Markdown content — nothing else.
"""
