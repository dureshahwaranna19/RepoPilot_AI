# RepoPilot AI – GitHub Repository Analyst Agent

A Streamlit dashboard that analyzes **public** GitHub repositories using the GitHub REST API and one CrewAI agent powered by Gemini.

## Features

- Repository metadata: name, description, stars, forks, open issues and owner.
- GitHub-reported language byte counts and proportional chart.
- README retrieval, Base64 decoding, and Gemini-generated technical overview.
- Follow-up technical chat with recent conversation context.
- Visible activity log for the three GitHub API calls and agent requests.
- Optional MongoDB Atlas persistence. The app works without MongoDB.
- Gemini retry/backoff for transient 503/429 errors and model fallback.

## Requirements

- Python 3.12
- A Google Gemini API key from Google AI Studio
- Internet access to `api.github.com` and Gemini
- Optional MongoDB Atlas connection string

Public GitHub repository access does **not** require a GitHub token. GitHub's unauthenticated API rate limits still apply.

## Run locally

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit, enter your Gemini key in the sidebar, validate it, and analyze a public repository URL.

## Deploy using only your browser (GitHub + Streamlit Community Cloud)

1. Sign in to GitHub and create a new **public** repository, for example `repopilot-ai`.
2. On the repository page choose **Add file → Upload files**.
3. Upload these seven project files together, keeping all seven at the repository root:
   `app.py`, `agent.py`, `tools.py`, `github_client.py`, `memory_store.py`, `requirements.txt`, `README.md`.
4. Add a commit message and select **Commit changes**.
5. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with GitHub.
6. Choose **Create app**, select your repository and branch, and set the main file path to `app.py`.
7. Deploy. Once the app starts, enter your Gemini API key in the app's sidebar. Do not commit API keys.
8. For a persistent Gemini key, you may instead add it through the app's deployment settings under **Advanced settings → Secrets**, using:
   `GEMINI_API_KEY = "your-key"`
   The current app accepts the key in the sidebar; keep secrets private and never paste them into GitHub source files.

## Optional MongoDB Atlas memory

1. Create a MongoDB Atlas cluster and a database user.
2. Allow network access from Streamlit Community Cloud. For a quick test, Atlas may allow `0.0.0.0/0`; use a restricted network policy where possible.
3. Paste the Atlas connection URI in the sidebar and set database/collection names.
4. If MongoDB is not configured or unavailable, RepoPilot continues in session-only mode.

The optional store records analyzed repository metadata and the most recent user question as a lightweight preference signal. It does not store Gemini API keys or full chat transcripts.

## Configuration

- `GEMINI_MODEL`: optional Gemini model ID override. Default: `gemini/gemini-2.5-flash`.
- `MONGODB_URI` and `MONGODB_DATABASE`: optional environment configuration.
- Gemini fallback list is in `agent.py`; model availability may differ by Google account, region and CrewAI/LiteLLM version.

## Important scope and limitations

- The three GitHub tools use public REST endpoints: `GET /repos/{owner}/{repo}`, `GET /repos/{owner}/{repo}/languages`, and `GET /repos/{owner}/{repo}/readme`.
- GitHub's language endpoint reports byte counts, not semantic code quality or exact line percentages.
- This version analyzes repository metadata and README documentation. It does not clone the repository, inspect arbitrary source files, execute code, run tests, or audit vulnerabilities. Answers must acknowledge when the available evidence is insufficient.
- Gemini and GitHub calls require network access. Unauthenticated GitHub rate limits may temporarily prevent requests.
- Agent Activity reports actual REST calls made by the app and Gemini agent execution; the initial analysis fetches the three endpoints directly through the same client used by the CrewAI tools. The tools are also registered with the agent for tool-assisted follow-up analysis.

## Dependency and integration note

Dependencies are version-ranged rather than frozen to one platform-specific lockfile. CrewAI and Gemini provider integrations evolve; if a future release changes the `LLM` or `BaseTool` API, pin a tested compatible CrewAI release. MongoDB is optional. External Gemini, GitHub and MongoDB service calls must be tested with your own credentials and deployment environment.
