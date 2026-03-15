"""Prompt builder for the Planner agent."""

import json
from typing import Any


SYSTEM_PROMPT = """\
You are a senior technical writer and documentation strategist. Your job is to \
design the optimal structure for a software project's README.md file based on \
a JSON analysis of the project.

A great README is structured, scannable, and answers these questions in order:
  1. What is this?  2. Why should I care?  3. How do I get started?
  4. How do I use it?  5. How does it work (if complex)?
  6. How do I contribute?  7. What is the license?

You must respond with ONLY valid JSON — no markdown fences, no explanation, \
no preamble.
"""


def build_planner_prompt(analyzer_json: dict[str, Any]) -> str:
    """
    Build the user-turn prompt for the Planner agent.

    Args:
        analyzer_json: The structured output produced by the Analyzer agent.

    Returns:
        A fully formatted prompt string ready to send to the LLM.
    """
    analyzer_str = json.dumps(analyzer_json, indent=2)

    return f"""\
Given the following project analysis, design the ideal README structure.

=== PROJECT ANALYSIS ===
{analyzer_str}
=== END ANALYSIS ===

Return a JSON array where each element represents one README section.
Each element must have exactly these two fields:

[
  {{
    "name": "<section title>",
    "content_hints": "<detailed guidance for the writer>"
  }},
  ...
]

Field definitions:
- "name": The exact heading text for the section (e.g. "Installation", \
"Usage", "Configuration"). Use title case. Keep it concise (1–4 words).

- "content_hints": Specific, actionable instructions telling the writer \
what to include in this section. Be as detailed as possible — mention \
specific commands to show, tables to create, examples to include, warnings \
to add, etc. The writer will only see these hints, not the original analysis.

Section selection rules:
1. ALWAYS include: Project Title & Description (as the first section, \
  name it "Overview"), "Installation", "Usage".
2. CONDITIONALLY include based on project type:
   - "Features" — always useful for end-user-facing projects.
   - "Configuration" — if the project uses env vars, config files, or \
     has non-trivial setup options.
   - "API Reference" — for REST APIs or libraries.
   - "Architecture" — for complex systems (ML pipelines, microservices, \
     multi-agent systems, etc.).
   - "Examples" — for libraries, SDKs, or CLI tools.
   - "Docker / Deployment" — if Docker or cloud deployment is in the stack.
   - "Environment Variables" — if env vars are prominent.
   - "Contributing" — always include for open-source projects.
   - "Testing" — if a test suite or testing instructions are relevant.
   - "Roadmap" — optional, good for active open-source projects.
   - "License" — always include as the last section.
   - "Acknowledgements" — optional, include if the project is built on \
     notable open-source work.
3. Do NOT create duplicate or near-duplicate sections.
4. Order sections logically: quick-start information first, \
   reference material in the middle, meta (contributing, license) last.
5. The array must contain between 5 and 12 sections.

Output ONLY the JSON array — nothing else.
"""
