# GitHub README Improver Agent

> An AI-powered multi-agent system that analyzes your GitHub repository or project description and generates a professional, production-ready `README.md` — complete with self-review and iterative improvement.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Agent Pipeline](#agent-pipeline)
- [Feedback Loop](#feedback-loop)
- [Project Structure](#project-structure)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [Streamlit UI](#streamlit-ui)
- [Running Tests](#running-tests)
- [Docker](#docker)
- [Environment Variables](#environment-variables)

---

## Overview

Most README generators fill in a template. This project thinks before it writes.

The agent pipeline accepts a GitHub URL, project description, or file structure — then reasons through four stages: understanding the project, planning the documentation, writing each section, and critically reviewing the output. If the quality score falls below a threshold, it automatically rewrites weak sections and reviews again.

---

## Features

- **4-Agent Pipeline** — Analyzer, Planner, Writer, and Critic agents working sequentially
- **Feedback Loop** — Critic scores the README (1–10); if score < 6, the Writer automatically rewrites weak sections (up to 2 revision cycles)
- **3 Input Modes** — GitHub URL, free-text description, or file/folder structure
- **GitHub Integration** — Fetches file tree directly from the GitHub API
- **Structured Context** — A shared `ProjectContext` object flows through all agents, preserving state
- **Streamlit UI** — Dark-themed interface with live preview, score visualization, and one-click download
- **REST API** — FastAPI backend with `/analyze` and `/generate` endpoints
- **Docker Ready** — Containerized for consistent deployment

---

## Architecture

```
User Input
    │
    ▼
┌─────────────────────────────────┐
│         FastAPI Backend         │
│                                 │
│  POST /analyze  POST /generate  │
└────────────┬────────────────────┘
             │
             ▼
     ┌───────────────┐
     │ ProjectContext │  ◄── Shared state object passed through all agents
     └───────┬───────┘
             │
    ┌────────▼────────┐
    │  Analyzer Agent  │  Detects project type, tech stack, purpose, features
    └────────┬─────────┘
             │
    ┌────────▼────────┐
    │  Planner Agent   │  Decides README sections and their order
    └────────┬─────────┘
             │
    ┌────────▼────────┐
    │  Writer Agent    │  Writes each section via individual LLM calls
    └────────┬─────────┘
             │
    ┌────────▼────────┐
    │  Critic Agent    │  Reviews README, scores quality, flags weak sections
    └────────┬─────────┘
             │
       score < 6?
       AND revisions < 2?
             │ YES
    ┌────────▼────────┐
    │  Writer (retry)  │  Rewrites only weak/missing sections with critic feedback
    └────────┬─────────┘
             │
    ┌────────▼────────┐
    │  Critic (retry)  │  Re-scores the revised README
    └────────┬─────────┘
             │
             ▼
      Final README + Review
```

---

## Agent Pipeline

### 1. Analyzer Agent
**Input:** Raw user text (description, URL, or file tree)
**Output:** Structured project metadata

| Field | Description |
|-------|-------------|
| `project_type` | Detected type — web app, CLI tool, library, ML model, REST API, etc. |
| `tech_stack` | Technologies, frameworks, and languages inferred from input |
| `main_purpose` | One-sentence description of what the project does |
| `key_features` | 3–8 bullet-point features |
| `has_existing_readme` | Whether an existing README was detected |

---

### 2. Planner Agent
**Input:** Analyzer output
**Output:** Ordered list of README sections

Decides which sections the README needs based on project type. A REST API project gets an API Reference section; a CLI tool gets a Commands section; an ML project gets a Model Architecture section. Each section includes `content_hints` — specific guidance passed to the Writer.

Default fallback sections (used if LLM fails):
`Overview → Features → Installation → Usage → Contributing → License`

---

### 3. Writer Agent
**Input:** Planned sections + project context
**Output:** Markdown content for each section + assembled `README.md`

Writes sections one by one with individual LLM calls for focused, high-quality output. The `Overview` section receives a project title as H1; all others use H2. On failure for any section, an error placeholder is inserted without crashing the pipeline.

Also supports `rewrite_sections()` — called by the feedback loop to selectively rewrite only weak or missing sections with critic feedback injected into the prompt.

---

### 4. Critic Agent
**Input:** Final assembled README + project summary
**Output:** Quality review

| Field | Description |
|-------|-------------|
| `overall_score` | 1–10 quality score |
| `missing_sections` | Sections that should exist but don't |
| `weak_sections` | Sections that exist but are thin or vague |
| `review_notes` | Prioritized, actionable improvement suggestions |

**Scoring rubric:**
- **1–3** — Severely incomplete
- **4–5** — Basic but missing key sections
- **6–7** — Serviceable, most sections present
- **8–9** — Professional, clear, well-structured
- **10** — Exceptional (rare)

---

## Feedback Loop

```
Writer → Critic
             │
        score < 6?
        AND revision_count < 2?
             │ YES
             ▼
    Collect: weak_sections + missing_sections
    Inject:  critic review_notes into rewrite prompt
    Rewrite: only those sections (not the whole README)
             │
             ▼
        Critic re-runs
             │
        Loop again if needed
             │
             ▼
        Final output
```

The `revision_count` is returned in the API response so you can see how many iterations the agent needed.

---

## Project Structure

```
GitHub-README-Improver-Agent/
│
├── agents/
│   ├── analyzer.py         # Analyzer Agent
│   ├── planner.py          # Planner Agent
│   ├── writer.py           # Writer Agent + rewrite_sections()
│   ├── critic.py           # Critic Agent
│   └── __init__.py
│
├── api/
│   ├── routes.py           # FastAPI endpoints + feedback loop logic
│   └── __init__.py
│
├── core/
│   ├── context.py          # Shared ProjectContext dataclass
│   ├── llm_client.py       # Groq API wrapper
│   └── __init__.py
│
├── prompts/
│   ├── analyzer_prompt.py  # Prompt for project analysis
│   ├── planner_prompt.py   # Prompt for section planning
│   ├── writer_prompt.py    # Prompt for writing + rewriting
│   └── critic_prompt.py    # Prompt for quality review
│
├── schemas/
│   ├── models.py           # Pydantic request/response models
│   └── __init__.py
│
├── tests/
│   ├── test_analyzer.py
│   ├── test_planner.py
│   ├── test_writer.py
│   ├── test_critic.py
│   └── __init__.py
│
├── streamlit_app.py        # Streamlit UI
├── main.py                 # FastAPI app entry point
├── Dockerfile
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Backend framework | FastAPI | REST API with async support |
| LLM provider | Groq API | Fast inference via LLaMA 3.3 70B |
| LLM model | `llama-3.3-70b-versatile` | README generation and review |
| Data validation | Pydantic v2 | Request/response schemas |
| HTTP client | httpx | Async GitHub API calls |
| Frontend | Streamlit | Interactive web UI |
| Environment | python-dotenv | API key management |
| Testing | pytest + pytest-asyncio | Unit tests for all agents |
| Container | Docker | Deployment packaging |

---

## Getting Started

### Prerequisites

- Python 3.11+
- A [Groq API key](https://console.groq.com) (free tier available)

### 1. Clone the repository

```bash
git clone https://github.com/your-username/github-readme-improver-agent.git
cd github-readme-improver-agent
```

### 2. Create a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and add your Groq API key:

```
GROQ_API_KEY=your_groq_api_key_here
```

### 5. Start the backend

```bash
python main.py
```

The API will be available at `http://localhost:8000`.
Swagger docs: `http://localhost:8000/docs`

### 6. Start the Streamlit UI (optional)

Open a second terminal:

```bash
source venv/bin/activate
streamlit run streamlit_app.py
```

The UI will open at `http://localhost:8501`.

---

## API Reference

### `GET /health`

Returns server status.

```json
{ "status": "ok" }
```

---

### `POST /analyze`

Runs only the Analyzer agent. Useful for testing or building custom pipelines.

**Request:**
```json
{
  "input_type": "github_url",
  "content": "https://github.com/owner/repo"
}
```

`input_type` options:

| Value | Description |
|-------|-------------|
| `github_url` | Public GitHub repository URL |
| `description` | Free-text project description |
| `file_structure` | Folder/file tree as plain text |

**Response:**
```json
{
  "project_type": "REST API",
  "tech_stack": ["Python", "FastAPI", "SQLite"],
  "main_purpose": "A todo management API with JWT authentication",
  "key_features": ["CRUD operations", "JWT auth", "SQLite persistence"],
  "has_existing_readme": false
}
```

---

### `POST /generate`

Runs the full 4-agent pipeline with feedback loop.

**Request:** Same as `/analyze`

**Response:**
```json
{
  "project_type": "REST API",
  "tech_stack": ["Python", "FastAPI", "SQLite"],
  "main_purpose": "...",
  "key_features": ["..."],
  "planned_sections": [
    { "name": "Overview", "content_hints": "..." },
    { "name": "Installation", "content_hints": "..." }
  ],
  "final_readme": "# Project Title\n\n...",
  "overall_score": 8,
  "missing_sections": [],
  "weak_sections": [],
  "review_notes": ["Consider adding a Docker section"],
  "revision_count": 1
}
```

---

## Streamlit UI

The UI provides a complete interface without needing to interact with the API directly.

**Features:**
- **3 input tabs** — GitHub URL, Description, File Structure
- **Live backend status** — Green/red indicator
- **4 stat cards** — Quality score, revision count, section count, character count
- **Project analysis panel** — Detected type, purpose, tech stack badges, feature pills
- **Critic review ring** — Color-coded score (green ≥ 7, yellow ≥ 4, red < 4)
- **README preview** — Rendered markdown view
- **Raw markdown view** — Monospace formatted output
- **Download button** — Export `README.md` directly

---

## Running Tests

```bash
pytest tests/ -v
```

Tests use mock LLM clients — no real API calls are made during testing.

```
tests/test_analyzer.py   — 14 tests
tests/test_planner.py    — 10 tests
tests/test_writer.py     — 11 tests
tests/test_critic.py     — 13 tests
```

---

## Docker

### Build

```bash
docker build -t readme-improver .
```

### Run

```bash
docker run -p 8000:8000 -e GROQ_API_KEY=your_key_here readme-improver
```

The container includes a health check that pings `/health` every 30 seconds.

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GROQ_API_KEY` | Yes | Your Groq API key from [console.groq.com](https://console.groq.com) |

> **Important:** Never commit your `.env` file. It is listed in `.gitignore` by default.

---

## How It Differs From Template-Based Generators

| Feature | Template Generators | This Project |
|---------|-------------------|--------------|
| Approach | Fill in blanks | Reason, plan, then write |
| Context awareness | None | Adapts to project type |
| Self-review | No | Yes — Critic scores and flags issues |
| Iterative improvement | No | Yes — Feedback loop rewrites weak sections |
| Transparency | None | Shows score, revision count, suggestions |

---

*Built with FastAPI · Groq · LLaMA 3.3 · Streamlit*
