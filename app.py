import os
import streamlit as st
import pandas as pd
import plotly.express as px

from agent import RepositoryAnalystAgent
from github_client import GitHubClient, GitHubAPIError
from memory_store import MemoryStore

st.set_page_config(page_title="RepoPilot AI", page_icon="🐙", layout="wide")

st.markdown("""
<style>
:root { --rp-bg:#0d1117; --rp-panel:#161b22; --rp-border:#30363d; --rp-muted:#8b949e; --rp-green:#238636; }
.stApp { background: #0d1117; color: #e6edf3; }
.block-container { padding-top: 1.6rem; max-width: 1450px; }
[data-testid="stSidebar"] { background:#010409; border-right:1px solid #30363d; }
.rp-hero { padding:1.2rem 1.4rem; border:1px solid #30363d; border-radius:14px; background:linear-gradient(120deg,#161b22,#0d1117); margin-bottom:1rem; }
.rp-sub { color:#8b949e; }
[data-testid="stMetric"] { background:#161b22; border:1px solid #30363d; padding:14px; border-radius:12px; }
.rp-panel { background:#161b22; border:1px solid #30363d; border-radius:12px; padding:1rem; }
.stButton>button[kind="primary"] { background:#238636; border-color:#238636; }
</style>
""", unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "analysis" not in st.session_state:
    st.session_state.analysis = None
if "activity" not in st.session_state:
    st.session_state.activity = []
if "repo_url" not in st.session_state:
    st.session_state.repo_url = ""
if "gemini_key" not in st.session_state:
    st.session_state.gemini_key = ""

memory = MemoryStore()

with st.sidebar:
    st.markdown("## 🐙 RepoPilot AI")
    st.caption("GitHub Repository Analyst Agent")
    st.divider()
    st.markdown("### AI Configuration")
    api_key = st.text_input(
        "Gemini API key", type="password", value=st.session_state.gemini_key,
        placeholder="Paste your Google AI Studio key"
    )
    if api_key != st.session_state.gemini_key:
        st.session_state.gemini_key = api_key
    st.caption("Key is kept in this Streamlit session and is not written to project files.")
    if st.button("Validate Gemini key", use_container_width=True):
        if not api_key.strip():
            st.warning("Enter a Gemini API key first.")
        else:
            with st.spinner("Checking Gemini access..."):
                try:
                    from agent import validate_gemini_key
                    model_name = validate_gemini_key(api_key.strip())
                    st.success(f"Gemini connection ready ({model_name}).")
                except Exception as exc:
                    st.error(f"Gemini validation failed: {exc}")
    st.divider()
    st.markdown("### Optional long-term memory")
    mongo_uri = st.text_input("MongoDB Atlas URI", type="password",
                              value=os.getenv("MONGODB_URI", ""),
                              placeholder="mongodb+srv://...")
    mongo_db = st.text_input("Database", value=os.getenv("MONGODB_DATABASE", "repopilot"))
    mongo_collection = st.text_input("Collection", value="user_memory")
    if mongo_uri.strip():
        memory.configure(mongo_uri.strip(), mongo_db.strip(), mongo_collection.strip())
        st.caption("MongoDB configured. Preferences and repository history may be saved.")
    else:
        memory.configure(None, None, None)
        st.caption("Disabled — session-only memory remains available.")
    st.divider()
    st.markdown("### Session")
    if st.button("＋ New Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.activity = []
        st.rerun()
    if st.button("Clear Analysis", use_container_width=True):
        st.session_state.analysis = None
        st.session_state.repo_url = ""
        st.session_state.messages = []
        st.session_state.activity = []
        st.rerun()

st.markdown("""
<div class="rp-hero">
  <h1 style="margin:0">🐙 RepoPilot AI</h1>
  <div class="rp-sub">Explore public GitHub repositories with an AI-powered technical analyst.</div>
</div>
""", unsafe_allow_html=True)

left, right = st.columns([3, 1])
with left:
    repo_url = st.text_input("GitHub repository URL", value=st.session_state.repo_url,
                             placeholder="https://github.com/owner/repository")
with right:
    st.write("")
    st.write("")
    analyze = st.button("Analyze Repository", type="primary", use_container_width=True)

if analyze:
    if not api_key.strip():
        st.error("Add a Gemini API key in the sidebar before analyzing.")
    else:
        try:
            client = GitHubClient()
            owner, repo = client.parse_repo_url(repo_url)
            with st.spinner("Collecting repository data and preparing the analyst..."):
                info = client.get_repository(owner, repo)
                languages = client.get_languages(owner, repo)
                readme = client.get_readme(owner, repo)
                analyst = RepositoryAnalystAgent(api_key.strip())
                summary = analyst.analyze_repository(info, languages, readme)
            st.session_state.analysis = {
                "info": info, "languages": languages, "readme": readme, "summary": summary,
                "owner": owner, "repo": repo
            }
            st.session_state.repo_url = repo_url
            st.session_state.messages = [{
                "role": "assistant",
                "content": summary
            }]
            st.session_state.activity = [
                "Repository Info Tool — GET /repos/{owner}/{repo}",
                "Language Analyzer Tool — GET /repos/{owner}/{repo}/languages",
                "README Reader Tool — GET /repos/{owner}/{repo}/readme",
                "RepositoryAnalystAgent — generated repository analysis with Gemini",
            ]
            memory.save_repository(owner, repo, info)
            st.success("Repository analysis completed.")
        except (GitHubAPIError, ValueError) as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"Analysis failed: {exc}")

analysis = st.session_state.analysis
if analysis:
    info = analysis["info"]
    st.markdown(f"### [{info.get('full_name', analysis['repo'])}]({info.get('html_url', repo_url)})")
    if info.get("description"):
        st.caption(info["description"])
    metrics = st.columns(5)
    metric_values = [
        ("⭐ Stars", info.get("stargazers_count", 0)),
        ("⑂ Forks", info.get("forks_count", 0)),
        ("◎ Open issues", info.get("open_issues_count", 0)),
        ("👤 Owner", info.get("owner", {}).get("login", analysis["owner"])),
        ("🌿 Default branch", info.get("default_branch", "—")),
    ]
    for col, (label, value) in zip(metrics, metric_values):
        col.metric(label, f"{value:,}" if isinstance(value, int) else value)

    overview, docs = st.columns([1, 1])
    with overview:
        st.markdown("#### Language breakdown")
        language_data = analysis["languages"]
        if language_data:
            frame = pd.DataFrame([{"Language": k, "Bytes": v} for k, v in language_data.items()])
            fig = px.pie(frame, names="Language", values="Bytes", hole=0.55)
            fig.update_layout(margin=dict(t=10, b=10, l=5, r=5), paper_bgcolor="#161b22",
                              plot_bgcolor="#161b22", font_color="#e6edf3", legend_title="")
            st.plotly_chart(fig, use_container_width=True)
            total = sum(language_data.values())
            for lang, size in sorted(language_data.items(), key=lambda x: x[1], reverse=True):
                st.caption(f"**{lang}** — {size / total:.1%} ({size:,} bytes)")
        else:
            st.info("GitHub did not report language data for this repository.")
    with docs:
        st.markdown("#### README overview")
        st.markdown(analysis["summary"])
        with st.expander("View README source"):
            if analysis["readme"].get("content"):
                st.code(analysis["readme"]["content"][:18000], language="markdown")
            else:
                st.info(analysis["readme"].get("message", "No README found."))

    st.divider()
    chat_col, activity_col = st.columns([2.2, 1])
    with chat_col:
        st.markdown("### Ask the repository analyst")
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
        question = st.chat_input("Ask about architecture, setup, dependencies, code structure...")
        if question:
            st.session_state.messages.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)
            history = st.session_state.messages[-9:-1]
            with st.chat_message("assistant"):
                with st.spinner("RepositoryAnalystAgent is thinking..."):
                    try:
                        answer, used_tools = RepositoryAnalystAgent(api_key.strip()).answer_question(
                            question, analysis, history
                        )
                        st.markdown(answer)
                        st.session_state.messages.append({"role": "assistant", "content": answer})
                        st.session_state.activity.extend(used_tools)
                        memory.save_preference("last_question", question)
                    except Exception as exc:
                        answer = f"I couldn't complete that answer: {exc}"
                        st.error(answer)
                        st.session_state.messages.append({"role": "assistant", "content": answer})
            st.rerun()
    with activity_col:
        st.markdown("### Agent Activity")
        st.markdown('<div class="rp-panel">', unsafe_allow_html=True)
        if st.session_state.activity:
            for item in reversed(st.session_state.activity[-12:]):
                st.markdown(f"- <span style='color:#3fb950'>●</span> {item}", unsafe_allow_html=True)
        else:
            st.caption("Tool calls will appear here after analysis.")
        st.markdown("</div>", unsafe_allow_html=True)
else:
    st.info("Paste a public GitHub repository URL and select **Analyze Repository** to begin.")
    st.markdown("**What RepoPilot can inspect**")
    c1, c2, c3 = st.columns(3)
    c1.markdown("**Repository metadata**\n\nStars, forks, issues, owner and default branch.")
    c2.markdown("**Language profile**\n\nGitHub-reported language byte counts and proportions.")
    c3.markdown("**Project documentation**\n\nREADME content, setup guidance and technical overview.")
