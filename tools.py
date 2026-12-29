"""CrewAI-compatible tools wrapping the GitHub public REST API."""
import json
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from github_client import GitHubClient


class RepositoryInput(BaseModel):
    owner: str = Field(description="GitHub repository owner or organization")
    repo: str = Field(description="GitHub repository name")


class RepositoryInfoTool(BaseTool):
    name: str = "Repository Info Tool"
    args_schema: type[BaseModel] = RepositoryInput
    description: str = "Fetch repository name, description, stars, forks, open issues and owner. Input JSON: {\"owner\":\"...\",\"repo\":\"...\"}."
    client: GitHubClient = Field(default_factory=GitHubClient, exclude=True)

    def _run(self, owner: str, repo: str) -> str:
        return json.dumps(self.client.get_repository(owner, repo), ensure_ascii=False)


class LanguageAnalyzerTool(BaseTool):
    name: str = "Language Analyzer Tool"
    args_schema: type[BaseModel] = RepositoryInput
    description: str = "Retrieve programming languages and their byte usage. Input JSON: {\"owner\":\"...\",\"repo\":\"...\"}."
    client: GitHubClient = Field(default_factory=GitHubClient, exclude=True)

    def _run(self, owner: str, repo: str) -> str:
        return json.dumps(self.client.get_languages(owner, repo), ensure_ascii=False)


class READMEReaderTool(BaseTool):
    name: str = "README Reader Tool"
    args_schema: type[BaseModel] = RepositoryInput
    description: str = "Fetch and decode repository README documentation. Input JSON: {\"owner\":\"...\",\"repo\":\"...\"}."
    client: GitHubClient = Field(default_factory=GitHubClient, exclude=True)

    def _run(self, owner: str, repo: str) -> str:
        return json.dumps(self.client.get_readme(owner, repo), ensure_ascii=False)
