"""Streamlit UI for the GitHub README Improver Agent."""

import time

import httpx
import streamlit as st

# ---------------------------------------------------------------------------
# Page config — must be the very first Streamlit call
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="README Improver Agent",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
API_BASE = "http://127.0.0.1:8000"
TIMEOUT  = 120.0  # seconds — generation can be slow


# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    /* ── Google Font ── */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

    /* ── Root variables ── */
    :root {
        --primary:      #6C63FF;
        --primary-dark: #5A52D5;
        --success:      #22C55E;
        --warning:      #F59E0B;
        --danger:       #EF4444;
        --bg-dark:      #0F0F1A;
        --bg-card:      #1A1A2E;
        --bg-input:     #16213E;
        --border:       #2A2A4A;
        --text-primary: #E8E8F0;
        --text-muted:   #9090B0;
        --radius:       12px;
    }

    /* ── Global ── */
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    .stApp {
        background: var(--bg-dark);
        color: var(--text-primary);
    }

    /* ── Hide default Streamlit chrome ── */
    #MainMenu, footer, header { visibility: hidden; }
    .block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1200px; }

    /* ── Hero banner ── */
    .hero {
        background: linear-gradient(135deg, #1A1A2E 0%, #16213E 50%, #0F3460 100%);
        border: 1px solid var(--border);
        border-radius: 20px;
        padding: 2.5rem 3rem;
        margin-bottom: 2rem;
        position: relative;
        overflow: hidden;
    }
    .hero::before {
        content: '';
        position: absolute;
        top: -50%; left: -50%;
        width: 200%; height: 200%;
        background: radial-gradient(circle at 70% 50%, rgba(108,99,255,0.15) 0%, transparent 60%);
        pointer-events: none;
    }
    .hero-title {
        font-size: 2.4rem;
        font-weight: 700;
        background: linear-gradient(135deg, #6C63FF, #A78BFA, #60A5FA);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        margin: 0 0 0.5rem 0;
        line-height: 1.2;
    }
    .hero-sub {
        color: var(--text-muted);
        font-size: 1.05rem;
        font-weight: 400;
        margin: 0;
    }
    .hero-badge {
        display: inline-block;
        background: rgba(108,99,255,0.2);
        border: 1px solid rgba(108,99,255,0.4);
        color: #A78BFA;
        padding: 0.25rem 0.75rem;
        border-radius: 20px;
        font-size: 0.78rem;
        font-weight: 500;
        margin-bottom: 1rem;
        letter-spacing: 0.05em;
        text-transform: uppercase;
    }

    /* ── Cards ── */
    .card {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 1.5rem;
        margin-bottom: 1.25rem;
    }
    .card-title {
        font-size: 0.85rem;
        font-weight: 600;
        color: var(--text-muted);
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 0.75rem;
    }

    /* ── Score ring ── */
    .score-container {
        display: flex;
        align-items: center;
        gap: 1.5rem;
    }
    .score-ring {
        width: 90px; height: 90px;
        border-radius: 50%;
        display: flex; align-items: center; justify-content: center;
        flex-shrink: 0;
        font-size: 1.9rem;
        font-weight: 700;
        border: 4px solid;
    }
    .score-ring.high   { border-color: var(--success); color: var(--success); background: rgba(34,197,94,0.1); }
    .score-ring.medium { border-color: var(--warning); color: var(--warning); background: rgba(245,158,11,0.1); }
    .score-ring.low    { border-color: var(--danger);  color: var(--danger);  background: rgba(239,68,68,0.1); }

    /* ── Tech badges ── */
    .badge-row { display: flex; flex-wrap: wrap; gap: 0.5rem; }
    .tech-badge {
        background: rgba(108,99,255,0.15);
        border: 1px solid rgba(108,99,255,0.35);
        color: #C4B5FD;
        padding: 0.3rem 0.75rem;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 500;
    }

    /* ── Feature pills ── */
    .feature-pill {
        background: rgba(96,165,250,0.1);
        border: 1px solid rgba(96,165,250,0.25);
        color: #93C5FD;
        padding: 0.3rem 0.75rem;
        border-radius: 8px;
        font-size: 0.82rem;
        margin-bottom: 0.4rem;
        display: block;
    }

    /* ── Stat boxes ── */
    .stat-row { display: flex; gap: 1rem; margin-bottom: 1rem; }
    .stat-box {
        flex: 1;
        background: var(--bg-input);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 0.9rem 1rem;
        text-align: center;
    }
    .stat-value { font-size: 1.6rem; font-weight: 700; color: var(--primary); }
    .stat-label { font-size: 0.75rem; color: var(--text-muted); margin-top: 0.2rem; }

    /* ── Review notes ── */
    .note-item {
        background: rgba(245,158,11,0.08);
        border-left: 3px solid var(--warning);
        border-radius: 0 8px 8px 0;
        padding: 0.6rem 1rem;
        margin-bottom: 0.5rem;
        font-size: 0.88rem;
        color: #FDE68A;
    }
    .missing-item {
        background: rgba(239,68,68,0.08);
        border-left: 3px solid var(--danger);
        border-radius: 0 8px 8px 0;
        padding: 0.6rem 1rem;
        margin-bottom: 0.5rem;
        font-size: 0.88rem;
        color: #FCA5A5;
    }

    /* ── README output ── */
    .readme-wrapper {
        background: #0D1117;
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 2rem;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.82rem;
        line-height: 1.7;
        color: #C9D1D9;
        overflow-x: auto;
        white-space: pre-wrap;
        word-break: break-word;
        max-height: 600px;
        overflow-y: auto;
    }

    /* ── Streamlit widget overrides ── */
    .stTextInput > div > div > input,
    .stTextArea > div > div > textarea {
        background: var(--bg-input) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        color: var(--text-primary) !important;
        font-family: 'Inter', sans-serif !important;
    }
    .stTextInput > div > div > input:focus,
    .stTextArea > div > div > textarea:focus {
        border-color: var(--primary) !important;
        box-shadow: 0 0 0 2px rgba(108,99,255,0.25) !important;
    }
    div[data-baseweb="tab-list"] {
        background: var(--bg-card) !important;
        border-radius: 10px !important;
        border: 1px solid var(--border) !important;
        gap: 4px !important;
        padding: 4px !important;
    }
    div[data-baseweb="tab"] {
        border-radius: 8px !important;
        color: var(--text-muted) !important;
        font-weight: 500 !important;
    }
    div[aria-selected="true"] {
        background: var(--primary) !important;
        color: white !important;
    }
    .stButton > button {
        background: linear-gradient(135deg, var(--primary), var(--primary-dark)) !important;
        color: white !important;
        border: none !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
        padding: 0.6rem 2rem !important;
        transition: all 0.2s ease !important;
        letter-spacing: 0.02em !important;
    }
    .stButton > button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 6px 20px rgba(108,99,255,0.4) !important;
    }
    .stDownloadButton > button {
        background: linear-gradient(135deg, #22C55E, #16A34A) !important;
        color: white !important;
        border: none !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        width: 100% !important;
    }
    .stSpinner > div { border-top-color: var(--primary) !important; }
    .stAlert { border-radius: 10px !important; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Helper: call the backend API
# ---------------------------------------------------------------------------
def call_api(endpoint: str, payload: dict) -> dict | None:
    """POST to the FastAPI backend and return parsed JSON or None on error."""
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            resp = client.post(f"{API_BASE}{endpoint}", json=payload)
            resp.raise_for_status()
            return resp.json()
    except httpx.ConnectError:
        st.error("Cannot connect to the backend. Make sure `python main.py` is running.")
        return None
    except httpx.HTTPStatusError as exc:
        try:
            detail = exc.response.json().get("detail", str(exc))
        except Exception:
            detail = str(exc)
        st.error(f"API error {exc.response.status_code}: {detail}")
        return None
    except Exception as exc:
        st.error(f"Unexpected error: {exc}")
        return None


def check_backend() -> bool:
    """Return True if the backend health endpoint responds."""
    try:
        with httpx.Client(timeout=5.0) as client:
            r = client.get(f"{API_BASE}/health")
            return r.status_code == 200
    except Exception:
        return False


def score_class(score: int) -> str:
    if score >= 7:
        return "high"
    if score >= 4:
        return "medium"
    return "low"


def score_emoji(score: int) -> str:
    if score >= 8:
        return "🏆"
    if score >= 6:
        return "✅"
    if score >= 4:
        return "⚠️"
    return "❌"


# ---------------------------------------------------------------------------
# Session state defaults
# ---------------------------------------------------------------------------
for key, default in {
    "result":        None,
    "readme_text":   "",
    "generating":    False,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


# ---------------------------------------------------------------------------
# Hero section
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero">
        <div class="hero-badge">⚡ Powered by Groq · LLaMA 3.3 · 4-Agent Pipeline</div>
        <h1 class="hero-title">GitHub README Improver</h1>
        <p class="hero-sub">
            Drop a GitHub URL or describe your project — the AI agent analyzes,
            plans, writes, and self-reviews a production-ready README for you.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Backend status indicator
# ---------------------------------------------------------------------------
backend_ok = check_backend()
if backend_ok:
    st.success("Backend online", icon="🟢")
else:
    st.error("Backend offline — run `python main.py` first", icon="🔴")


# ---------------------------------------------------------------------------
# Input panel
# ---------------------------------------------------------------------------
st.markdown("### 📥 Project Input")
tab_url, tab_desc, tab_tree = st.tabs(["🔗 GitHub URL", "📝 Description", "🗂️ File Structure"])

input_type = None
content     = None

with tab_url:
    st.markdown("Paste your public GitHub repository URL.")
    url_val = st.text_input(
        "Repository URL",
        placeholder="https://github.com/owner/repo",
        label_visibility="collapsed",
    )
    if url_val.strip():
        input_type = "github_url"
        content    = url_val.strip()

with tab_desc:
    st.markdown("Describe your project in a few sentences.")
    desc_val = st.text_area(
        "Project description",
        placeholder="e.g. A FastAPI-based REST API for a todo app with SQLite database and JWT authentication.",
        height=130,
        label_visibility="collapsed",
    )
    if desc_val.strip():
        input_type = "description"
        content    = desc_val.strip()

with tab_tree:
    st.markdown("Paste your project's folder/file structure.")
    tree_val = st.text_area(
        "File structure",
        placeholder="e.g.\nmy-project/\n├── src/\n│   ├── main.py\n│   └── utils.py\n├── tests/\n└── requirements.txt",
        height=130,
        label_visibility="collapsed",
    )
    if tree_val.strip():
        input_type = "file_structure"
        content    = tree_val.strip()


# ---------------------------------------------------------------------------
# Generate button
# ---------------------------------------------------------------------------
st.markdown("<br>", unsafe_allow_html=True)
col_btn, col_spacer = st.columns([1, 3])
with col_btn:
    generate_clicked = st.button(
        "✨ Generate README",
        disabled=not backend_ok or not content,
        use_container_width=True,
    )

if generate_clicked and content and input_type:
    st.session_state.result      = None
    st.session_state.readme_text = ""

    with st.spinner("🤖 Agent pipeline running — Analyzing → Planning → Writing → Reviewing…"):
        start = time.time()
        data  = call_api("/generate", {"input_type": input_type, "content": content})
        elapsed = time.time() - start

    if data:
        st.session_state.result      = data
        st.session_state.readme_text = data.get("final_readme", "")
        st.toast(f"Done in {elapsed:.1f}s", icon="🎉")


# ---------------------------------------------------------------------------
# Results panel
# ---------------------------------------------------------------------------
if st.session_state.result:
    data = st.session_state.result
    st.markdown("---")
    st.markdown("## 📊 Results")

    # ── Top stats row ──────────────────────────────────────────────────────
    score     = data.get("overall_score", 0)
    revisions = data.get("revision_count", 0)
    sections  = len(data.get("planned_sections", []))
    readme_len = len(data.get("final_readme", ""))

    st.markdown(
        f"""
        <div class="stat-row">
            <div class="stat-box">
                <div class="stat-value">{score}/10</div>
                <div class="stat-label">Quality Score</div>
            </div>
            <div class="stat-box">
                <div class="stat-value">{revisions}</div>
                <div class="stat-label">Revisions</div>
            </div>
            <div class="stat-box">
                <div class="stat-value">{sections}</div>
                <div class="stat-label">Sections</div>
            </div>
            <div class="stat-box">
                <div class="stat-value">{readme_len:,}</div>
                <div class="stat-label">Characters</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Two-column layout ──────────────────────────────────────────────────
    col_left, col_right = st.columns([1, 1], gap="large")

    with col_left:
        # Project analysis card
        st.markdown(
            '<div class="card"><div class="card-title">🔍 Project Analysis</div>',
            unsafe_allow_html=True,
        )
        ptype   = data.get("project_type", "—")
        purpose = data.get("main_purpose", "—")
        st.markdown(f"**Type:** `{ptype}`")
        st.markdown(f"**Purpose:** {purpose}")

        tech_stack = data.get("tech_stack", [])
        if tech_stack:
            badges = "".join(f'<span class="tech-badge">{t}</span>' for t in tech_stack)
            st.markdown(
                f'<div style="margin-top:0.75rem"><div class="card-title">Tech Stack</div>'
                f'<div class="badge-row">{badges}</div></div>',
                unsafe_allow_html=True,
            )

        features = data.get("key_features", [])
        if features:
            pills = "".join(f'<span class="feature-pill">• {f}</span>' for f in features)
            st.markdown(
                f'<div style="margin-top:0.75rem"><div class="card-title">Key Features</div>'
                f'{pills}</div>',
                unsafe_allow_html=True,
            )

        st.markdown("</div>", unsafe_allow_html=True)

        # Critic review card
        sc    = score_class(score)
        emoji = score_emoji(score)
        st.markdown(
            f"""
            <div class="card">
                <div class="card-title">🎯 Critic Review</div>
                <div class="score-container">
                    <div class="score-ring {sc}">{score}</div>
                    <div>
                        <div style="font-size:1.1rem;font-weight:600;color:var(--text-primary)">
                            {emoji} {'Excellent' if score >= 8 else 'Good' if score >= 6 else 'Needs Work' if score >= 4 else 'Poor'}
                        </div>
                        <div style="color:var(--text-muted);font-size:0.85rem;margin-top:0.25rem">
                            {'Revised ' + str(revisions) + ' time(s) by feedback loop' if revisions else 'No revision needed'}
                        </div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Review notes
        notes = data.get("review_notes", [])
        if notes:
            notes_html = "".join(f'<div class="note-item">💡 {n}</div>' for n in notes)
            st.markdown(
                f'<div class="card"><div class="card-title">📋 Suggestions</div>{notes_html}</div>',
                unsafe_allow_html=True,
            )

        # Missing sections
        missing = data.get("missing_sections", [])
        if missing:
            missing_html = "".join(f'<div class="missing-item">⚠️ {m}</div>' for m in missing)
            st.markdown(
                f'<div class="card"><div class="card-title">❌ Missing Sections</div>{missing_html}</div>',
                unsafe_allow_html=True,
            )

    with col_right:
        # README output tabs
        view_tab, raw_tab = st.tabs(["👁️ Preview", "📄 Raw Markdown"])

        readme_md = data.get("final_readme", "")

        with view_tab:
            st.markdown(readme_md)

        with raw_tab:
            st.markdown(
                f'<div class="readme-wrapper">{readme_md}</div>',
                unsafe_allow_html=True,
            )

        # Download button
        st.download_button(
            label="⬇️  Download README.md",
            data=readme_md,
            file_name="README.md",
            mime="text/markdown",
            use_container_width=True,
        )

        # Planned sections expander
        sections_data = data.get("planned_sections", [])
        if sections_data:
            with st.expander("📑 View Planned Sections"):
                for i, s in enumerate(sections_data, 1):
                    name  = s.get("name", "—")
                    hints = s.get("content_hints", "")
                    st.markdown(f"**{i}. {name}**")
                    if hints:
                        st.caption(hints)


# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div style="text-align:center;margin-top:3rem;color:#4A4A6A;font-size:0.8rem;">
        GitHub README Improver Agent &nbsp;·&nbsp;
        Built with FastAPI + Groq + Streamlit &nbsp;·&nbsp;
        4-Agent Pipeline with Feedback Loop
    </div>
    """,
    unsafe_allow_html=True,
)
