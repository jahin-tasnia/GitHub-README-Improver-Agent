"""Prompt builder for the Analyzer agent."""


SYSTEM_PROMPT = """\
You are an expert software architect and technical analyst. Your job is to \
analyze a software project and produce a precise, structured JSON description \
of it. You are meticulous, accurate, and never hallucinate technology that is \
not clearly evidenced in the provided input.

You must respond with ONLY valid JSON — no markdown fences, no explanation, \
no preamble. The JSON must conform exactly to the schema described in the \
user message.
"""


def build_analyzer_prompt(raw_input: str) -> str:
    """
    Build the user-turn prompt for the Analyzer agent.

    Args:
        raw_input: The user-supplied project description, GitHub URL content,
                   or file-tree listing.

    Returns:
        A fully formatted prompt string ready to send to the LLM.
    """
    return f"""\
Analyze the following software project input and extract key information about it.

=== PROJECT INPUT ===
{raw_input}
=== END INPUT ===

Your task is to return a single JSON object with the following fields:

{{
  "project_type": "<string>",
  "tech_stack": ["<string>", ...],
  "main_purpose": "<string>",
  "key_features": ["<string>", ...],
  "has_existing_readme": <true|false>
}}

Field definitions:
- "project_type": One of: "web app", "CLI tool", "library / package", \
"REST API", "machine learning / AI", "data pipeline", "mobile app", \
"desktop app", "DevOps / infrastructure", "game", "monorepo", or \
"other: <brief description>". Choose the most specific label that applies.

- "tech_stack": A deduplicated list of every programming language, framework, \
runtime, database, cloud service, or significant library that can be \
confidently inferred from the input. Examples: "Python 3.11", "FastAPI", \
"PostgreSQL", "React", "Docker", "AWS Lambda". List only what is evidenced — \
do NOT guess.

- "main_purpose": A single, clear sentence (max 30 words) summarising what \
the project does and who it is for.

- "key_features": Between 3 and 8 concrete, specific features of the project. \
Each item should be a short phrase (5–15 words). Focus on user-visible \
functionality, not implementation details.

- "has_existing_readme": true if the input mentions or includes an existing \
README file; false otherwise.

Important rules:
1. Output ONLY the JSON object — nothing else.
2. All string values must be properly escaped.
3. If the input is vague or minimal, make reasonable inferences but stay \
conservative; do not fabricate specifics.
4. tech_stack must be a list even if only one technology is identified.
5. key_features must be a list even if only one feature is identified.
"""
