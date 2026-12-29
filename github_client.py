import base64
import re
from typing import Any
import requests


class GitHubAPIError(RuntimeError):
    """Raised when GitHub's public REST API cannot provide requested data."""


class GitHubClient:
    BASE_URL = "https://api.github.com"

    def __init__(self, timeout: int = 20):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "RepoPilot-AI/1.0",
        })

    @staticmethod
    def parse_repo_url(url: str) -> tuple[str, str]:
        value = (url or "").strip().rstrip("/")
        match = re.match(
            r"^(?:https?://)?(?:www\.)?github\.com/([^/\s]+)/([^/\s#?]+)(?:\.git)?(?:[/?#].*)?$",
            value, re.IGNORECASE
        )
        if not match:
            raise ValueError("Enter a valid public GitHub URL, e.g. https://github.com/owner/repository")
        owner, repo = match.group(1), re.sub(r"\.git$", "", match.group(2), flags=re.I)
        if owner.lower() in {"settings", "features", "topics", "marketplace", "orgs"}:
            raise ValueError("That URL does not look like a repository.")
        return owner, repo

    def _get(self, endpoint: str) -> Any:
        url = f"{self.BASE_URL}{endpoint}"
        try:
            response = self.session.get(url, timeout=self.timeout)
        except requests.RequestException as exc:
            raise GitHubAPIError(f"Could not reach GitHub: {exc}") from exc
        if response.status_code == 404:
            raise GitHubAPIError("Repository or README not found. Check the URL and confirm it is public.")
        if response.status_code == 403:
            remaining = response.headers.get("X-RateLimit-Remaining", "unknown")
            raise GitHubAPIError(f"GitHub rate limit or access restriction (remaining: {remaining}). Try again later.")
        if not response.ok:
            raise GitHubAPIError(f"GitHub API returned HTTP {response.status_code}: {response.text[:300]}")
        try:
            return response.json()
        except ValueError as exc:
            raise GitHubAPIError("GitHub returned an invalid JSON response.") from exc

    def get_repository(self, owner: str, repo: str) -> dict:
        data = self._get(f"/repos/{owner}/{repo}")
        return {
            "id": data.get("id"),
            "name": data.get("name"),
            "full_name": data.get("full_name"),
            "description": data.get("description"),
            "html_url": data.get("html_url"),
            "stargazers_count": data.get("stargazers_count", 0),
            "forks_count": data.get("forks_count", 0),
            "open_issues_count": data.get("open_issues_count", 0),
            "owner": {"login": data.get("owner", {}).get("login")},
            "default_branch": data.get("default_branch"),
            "license": (data.get("license") or {}).get("spdx_id"),
            "created_at": data.get("created_at"),
            "updated_at": data.get("updated_at"),
            "topics": data.get("topics", []),
        }

    def get_languages(self, owner: str, repo: str) -> dict[str, int]:
        data = self._get(f"/repos/{owner}/{repo}/languages")
        return {str(k): int(v) for k, v in data.items()}

    def get_readme(self, owner: str, repo: str) -> dict:
        try:
            data = self._get(f"/repos/{owner}/{repo}/readme")
        except GitHubAPIError as exc:
            if "not found" in str(exc).lower():
                return {"content": "", "name": "", "html_url": "", "message": "No README file was found."}
            raise
        encoded = data.get("content", "")
        try:
            content = base64.b64decode(encoded).decode("utf-8", errors="replace")
        except (ValueError, TypeError):
            content = ""
        return {
            "content": content,
            "name": data.get("name", "README"),
            "html_url": data.get("html_url", ""),
            "message": "" if content else "README exists but could not be decoded.",
        }
