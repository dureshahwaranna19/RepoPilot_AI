import os
import time
from typing import Any

from crewai import Agent, Crew, LLM, Process, Task
from github_client import GitHubClient
from tools import RepositoryInfoTool, LanguageAnalyzerTool, READMEReaderTool

# Model IDs are configurable because Gemini model availability can vary by account/region.
DEFAULT_MODELS = [
    os.getenv("GEMINI_MODEL", "gemini/gemini-2.5-flash"),
    "gemini/gemini-2.0-flash",
]


def _make_llm(api_key: str, model: str) -> LLM:
    return LLM(
        model=model,
        api_key=api_key,
        temperature=0.2,
        max_retries=0,
        timeout=90,
    )


def _is_retryable(exc: Exception) -> bool:
    message = str(exc).lower()
    return any(token in message for token in ("503", "429", "resource_exhausted",
                                               "service_unavailable", "overloaded",
                                               "rate limit", "temporarily unavailable"))


def _call_with_fallback(api_key: str, operation):
    errors = []
    for model in DEFAULT_MODELS:
        for attempt in range(3):
            try:
                return operation(_make_llm(api_key, model)), model
            except Exception as exc:
                errors.append(f"{model}: {exc}")
                if not _is_retryable(exc) or attempt == 2:
                    break
                time.sleep(min(2 ** attempt, 8))
    raise RuntimeError("Gemini request failed after retries/model fallbacks. " +
                       " | ".join(errors[-3:])[:1200])


def validate_gemini_key(api_key: str) -> str:
    def probe(llm):
        return llm.call([{"role": "user", "content": "Reply with exactly: RepoPilot connection OK"}])
    _, model = _call_with_fallback(api_key, probe)
    return model


class RepositoryAnalystAgent:
    """One CrewAI analyst agent backed by three GitHub REST API tools."""

    def __init__(self, api_key: str):
        if not api_key or not api_key.strip():
            raise ValueError("A Gemini API key is required.")
        self.api_key = api_key.strip()
        self.tools = [RepositoryInfoTool(), LanguageAnalyzerTool(), READMEReaderTool()]

    def _agent(self, llm):
        return Agent(
            role="Senior GitHub Repository Analyst",
            goal="Explain repository structure, purpose, technologies and engineering trade-offs accurately.",
            backstory=("You are a careful software engineer. Ground every claim in supplied GitHub "
                       "metadata, language statistics and README text. Clearly distinguish facts from "
                       "reasonable inferences. Never invent files, dependencies, architecture or test results."),
            tools=self.tools,
            llm=llm,
            verbose=False,
            allow_delegation=False,
        )

    def analyze_repository(self, info: dict, languages: dict, readme: dict) -> str:
        context = (
            f"Repository metadata:\n{info}\n\nLanguage bytes:\n{languages}\n\n"
            f"README ({readme.get('name')}):\n{readme.get('content', '')[:24000]}\n"
        )
        prompt = (
            "Analyze this public GitHub repository for a developer. Produce a concise but useful report "
            "with: purpose and project overview; language profile; documented setup/use; key technical "
            "components or architecture only where evidence exists; strengths/risks or unknowns; "
            "three useful next inspection steps. Do not claim to have inspected source files beyond README.\n\n"
            + context
        )
        def run(llm):
            agent = self._agent(llm)
            task = Task(description=prompt, expected_output="A clear Markdown repository analysis.", agent=agent)
            return Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False).kickoff()
        result, _ = _call_with_fallback(self.api_key, run)
        return str(result)

    def answer_question(self, question: str, analysis: dict, history: list[dict]) -> tuple[str, list[str]]:
        info = analysis["info"]
        context = (
            f"Repository: {info.get('full_name')}\nMetadata: {info}\n"
            f"Languages: {analysis['languages']}\n"
            f"README:\n{analysis['readme'].get('content', '')[:18000]}\n"
        )
        recent = "\n".join(f"{m['role']}: {m['content']}" for m in history[-6:])
        prompt = (
            "Answer the user's technical question using the repository context. If the README and metadata "
            "do not contain enough evidence, say so and explain what source files would need inspection. "
            "Do not fabricate code details. Use short headings or bullets when useful.\n\n"
            f"{context}\nRecent conversation:\n{recent}\n\nQuestion: {question}"
        )
        def run(llm):
            agent = self._agent(llm)
            task = Task(description=prompt, expected_output="A grounded technical answer in Markdown.", agent=agent)
            return Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False).kickoff()
        result, model = _call_with_fallback(self.api_key, run)
        return str(result), [f"RepositoryAnalystAgent — Gemini model {model} answered follow-up"]
