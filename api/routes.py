"""FastAPI route definitions for the GitHub README Improver API."""

import logging
import re
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException

from agents.analyzer import AnalyzerAgent
from agents.critic import CriticAgent
from agents.planner import PlannerAgent
from agents.writer import WriterAgent
from core.context import ProjectContext
from core.llm_client import LLMClient
from schemas.models import AnalyzeResponse, GenerateRequest, GenerateResponse

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_GITHUB_TREE_URL = "https://api.github.com/repos/{owner}/{repo}/git/trees/HEAD?recursive=1"
_GITHUB_HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "github-readme-improver/1.0",
}


def _get_llm_client() -> LLMClient:
    """Construct a fresh LLMClient; raises HTTPException on misconfiguration."""
    try:
        return LLMClient()
    except EnvironmentError as exc:
        logger.error("LLMClient init failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


async def _resolve_input(request: GenerateRequest) -> str:
    """
    Convert the incoming request into a plain-text string for the pipeline.

    - "description"     → pass through as-is
    - "file_structure"  → pass through as-is
    - "github_url"      → fetch repo tree from GitHub API and format it
    """
    if request.input_type in ("description", "file_structure"):
        return request.content.strip()

    # github_url: fetch the file tree
    owner, repo = _parse_github_url(request.content)
    url = _GITHUB_TREE_URL.format(owner=owner, repo=repo)
    logger.info("Fetching GitHub tree: %s", url)

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.get(url, headers=_GITHUB_HEADERS)
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error("GitHub API error: %s", exc)
            raise HTTPException(
                status_code=502,
                detail=f"GitHub API returned {exc.response.status_code} for {url}",
            ) from exc
        except httpx.RequestError as exc:
            logger.error("GitHub request error: %s", exc)
            raise HTTPException(
                status_code=502,
                detail=f"Failed to reach GitHub API: {exc}",
            ) from exc

    data = resp.json()
    tree = data.get("tree", [])
    if not tree:
        raise HTTPException(
            status_code=422,
            detail="GitHub API returned an empty file tree for this repository.",
        )

    file_paths = [item["path"] for item in tree if item.get("type") == "blob"]
    file_listing = "\n".join(file_paths)

    return (
        f"GitHub Repository: https://github.com/{owner}/{repo}\n\n"
        f"File tree ({len(file_paths)} files):\n{file_listing}"
    )


def _parse_github_url(url: str) -> tuple[str, str]:
    """
    Extract (owner, repo) from a GitHub URL.

    Accepts formats:
    - https://github.com/owner/repo
    - https://github.com/owner/repo.git
    - github.com/owner/repo

    Raises HTTPException(422) if the URL cannot be parsed.
    """
    url = url.strip().rstrip("/")
    if not url.startswith("http"):
        url = "https://" + url

    parsed = urlparse(url)
    path_parts = [p for p in parsed.path.strip("/").split("/") if p]

    if parsed.netloc not in ("github.com", "www.github.com") or len(path_parts) < 2:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Cannot parse GitHub URL '{url}'. "
                "Expected format: https://github.com/owner/repo"
            ),
        )

    owner = path_parts[0]
    repo = path_parts[1].removesuffix(".git")
    return owner, repo


def _build_generate_response(context: ProjectContext) -> GenerateResponse:
    """Map a completed ProjectContext onto a GenerateResponse."""
    return GenerateResponse(
        project_type=context.project_type,
        tech_stack=context.tech_stack,
        main_purpose=context.main_purpose,
        key_features=context.key_features,
        planned_sections=context.planned_sections,
        final_readme=context.final_readme,
        overall_score=context.overall_score,
        missing_sections=context.missing_sections,
        weak_sections=context.weak_sections,
        review_notes=context.review_notes,
        revision_count=context.revision_count,
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Return a simple health status."""
    return {"status": "ok"}


@router.post("/analyze", response_model=AnalyzeResponse, tags=["Pipeline"])
async def analyze(request: GenerateRequest) -> AnalyzeResponse:
    """
    Run ONLY the Analyzer agent on the provided project input.

    Returns a structured JSON description of the project: type, tech stack,
    main purpose, and key features.
    """
    logger.info("POST /analyze | input_type=%s", request.input_type)

    raw_input = await _resolve_input(request)
    context = ProjectContext(raw_input=raw_input)

    llm = _get_llm_client()
    analyzer = AnalyzerAgent(llm_client=llm)
    context = analyzer.run(context)

    return AnalyzeResponse(
        project_type=context.project_type,
        tech_stack=context.tech_stack,
        main_purpose=context.main_purpose,
        key_features=context.key_features,
        has_existing_readme=context.has_existing_readme,
    )


@router.post("/generate", response_model=GenerateResponse, tags=["Pipeline"])
async def generate(request: GenerateRequest) -> GenerateResponse:
    """
    Run the full agentic pipeline with feedback loop:
    Analyzer → Planner → Writer → Critic → (rewrite if score < 6, max 2 retries)

    Returns the generated README.md along with the Critic's final review.
    """
    logger.info("POST /generate | input_type=%s", request.input_type)

    raw_input = await _resolve_input(request)
    context = ProjectContext(raw_input=raw_input)

    llm = _get_llm_client()

    # Stage 1: Analyze
    logger.info("Pipeline stage 1/4: Analyzer")
    context = AnalyzerAgent(llm_client=llm).run(context)

    # Stage 2: Plan
    logger.info("Pipeline stage 2/4: Planner")
    context = PlannerAgent(llm_client=llm).run(context)

    # Stage 3: Write
    logger.info("Pipeline stage 3/4: Writer")
    writer = WriterAgent(llm_client=llm)
    context = writer.run(context)

    # Stage 4: Critique + Feedback Loop
    _SCORE_THRESHOLD = 6
    _MAX_REVISIONS = 2
    critic = CriticAgent(llm_client=llm)

    logger.info("Pipeline stage 4/4: Critic (attempt 1)")
    context = critic.run(context)

    while context.overall_score < _SCORE_THRESHOLD and context.revision_count < _MAX_REVISIONS:
        context.revision_count += 1
        logger.info(
            "Feedback loop: score=%d < %d — starting revision %d/%d",
            context.overall_score,
            _SCORE_THRESHOLD,
            context.revision_count,
            _MAX_REVISIONS,
        )

        # Collect sections to rewrite: weak + missing
        sections_to_rewrite = list(
            dict.fromkeys(context.weak_sections + context.missing_sections)
        )

        logger.info("Feedback loop: rewriting sections: %s", sections_to_rewrite)
        context = writer.rewrite_sections(
            context=context,
            sections_to_rewrite=sections_to_rewrite,
            critic_feedback=context.review_notes,
        )

        logger.info("Feedback loop: re-running Critic (attempt %d)", context.revision_count + 1)
        context = critic.run(context)

    if context.revision_count > 0:
        logger.info(
            "Feedback loop complete after %d revision(s). final score=%d",
            context.revision_count,
            context.overall_score,
        )
    else:
        logger.info("No revision needed. score=%d", context.overall_score)

    logger.info(
        "Pipeline complete. score=%d | revisions=%d | readme_len=%d",
        context.overall_score,
        context.revision_count,
        len(context.final_readme),
    )
    return _build_generate_response(context)
