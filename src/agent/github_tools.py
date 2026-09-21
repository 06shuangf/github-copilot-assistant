"""GitHub tool layer: PyGithub wrappers exposed as LangChain tools.

Each tool returns a compact JSON string so the agent can cite structured
facts (numbers, dates, labels) instead of free-form text.
"""

from __future__ import annotations

import json
from typing import Any

from github import Auth, Github, GithubException
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from .config import Settings


def _client(settings: Settings) -> Github:
    """Create a PyGithub client (authenticated when a token is available)."""
    if settings.github_token:
        return Github(auth=Auth.Token(settings.github_token))
    return Github()


def _issue_to_dict(issue: Any) -> dict[str, Any]:
    return {
        "number": issue.number,
        "title": issue.title,
        "state": issue.state,
        "author": issue.user.login if issue.user else None,
        "created_at": issue.created_at.isoformat() if issue.created_at else None,
        "closed_at": issue.closed_at.isoformat() if issue.closed_at else None,
        "labels": [label.name for label in issue.labels],
        "comments": issue.comments,
        "url": issue.html_url,
    }


def _pr_to_dict(pr: Any) -> dict[str, Any]:
    return {
        "number": pr.number,
        "title": pr.title,
        "state": pr.state,
        "draft": pr.draft,
        "author": pr.user.login if pr.user else None,
        "created_at": pr.created_at.isoformat() if pr.created_at else None,
        "merged_at": pr.merged_at.isoformat() if pr.merged_at else None,
        "review_comments": pr.review_comments,
        "additions": pr.additions,
        "deletions": pr.deletions,
        "url": pr.html_url,
    }


class SearchReposInput(BaseModel):
    query: str = Field(description="GitHub search query, e.g. 'langgraph language:python stars:>1000'")
    limit: int = Field(default=5, ge=1, le=20, description="Max repos to return")


@tool(args_schema=SearchReposInput)
def search_repos(query: str, limit: int = 5, *, settings: Settings | None = None) -> str:
    """Search GitHub repositories and return name, stars, language, and description."""
    try:
        repos = _client(settings or _default_settings()).search_repositories(query, sort="stars")[:limit]
        results = [
            {
                "full_name": repo.full_name,
                "stars": repo.stargazers_count,
                "language": repo.language,
                "description": repo.description,
                "url": repo.html_url,
            }
            for repo in repos
        ]
        return json.dumps({"repos": results}, ensure_ascii=False)
    except GithubException as exc:
        return json.dumps({"error": f"GitHub API error: {exc.status} {exc.data}"}, ensure_ascii=False)


class GetRepoInput(BaseModel):
    full_name: str = Field(description="Repository full name 'owner/repo', e.g. 'langchain-ai/langgraph'")


@tool(args_schema=GetRepoInput)
def get_repo_info(full_name: str, *, settings: Settings | None = None) -> str:
    """Get key facts about one repository: stars, forks, open issues, topics, default branch."""
    try:
        repo = _client(settings or _default_settings()).get_repo(full_name)
        info = {
            "full_name": repo.full_name,
            "description": repo.description,
            "stars": repo.stargazers_count,
            "forks": repo.forks_count,
            "open_issues": repo.open_issues_count,
            "language": repo.language,
            "topics": repo.get_topics(),
            "default_branch": repo.default_branch,
            "created_at": repo.created_at.isoformat() if repo.created_at else None,
            "updated_at": repo.updated_at.isoformat() if repo.updated_at else None,
            "url": repo.html_url,
        }
        return json.dumps(info, ensure_ascii=False)
    except GithubException as exc:
        return json.dumps({"error": f"GitHub API error: {exc.status} {exc.data}"}, ensure_ascii=False)


class ListIssuesInput(BaseModel):
    full_name: str = Field(description="Repository full name 'owner/repo'")
    state: str = Field(default="all", description="'open', 'closed', or 'all'")
    limit: int = Field(default=10, ge=1, le=30, description="Max issues to return")


@tool(args_schema=ListIssuesInput)
def list_issues(full_name: str, state: str = "all", limit: int = 10, *, settings: Settings | None = None) -> str:
    """List recent issues of a repository (newest first)."""
    try:
        issues = _client(settings or _default_settings()).get_repo(full_name).get_issues(state=state)[:limit]
        return json.dumps(
            {"issues": [_issue_to_dict(i) for i in issues]},
            ensure_ascii=False,
        )
    except GithubException as exc:
        return json.dumps({"error": f"GitHub API error: {exc.status} {exc.data}"}, ensure_ascii=False)


class ListPullRequestsInput(BaseModel):
    full_name: str = Field(description="Repository full name 'owner/repo'")
    state: str = Field(default="open", description="'open', 'closed', or 'all'")
    limit: int = Field(default=10, ge=1, le=30, description="Max PRs to return")


@tool(args_schema=ListPullRequestsInput)
def list_pull_requests(full_name: str, state: str = "open", limit: int = 10, *, settings: Settings | None = None) -> str:
    """List recent pull requests of a repository (newest first)."""
    try:
        prs = (
            _client(settings or _default_settings())
            .get_repo(full_name)
            .get_pulls(state=state, sort="created", direction="desc")[:limit]
        )
        return json.dumps({"pulls": [_pr_to_dict(p) for p in prs]}, ensure_ascii=False)
    except GithubException as exc:
        return json.dumps({"error": f"GitHub API error: {exc.status} {exc.data}"}, ensure_ascii=False)


class GetUserInput(BaseModel):
    username: str = Field(description="GitHub username")


@tool(args_schema=GetUserInput)
def get_user_profile(username: str, *, settings: Settings | None = None) -> str:
    """Get a GitHub user's profile: name, bio, public repos, followers, company."""
    try:
        user = _client(settings or _default_settings()).get_user(username)
        profile = {
            "login": user.login,
            "name": user.name,
            "bio": user.bio,
            "company": user.company,
            "location": user.location,
            "public_repos": user.public_repos,
            "followers": user.followers,
            "following": user.following,
            "url": user.html_url,
        }
        return json.dumps(profile, ensure_ascii=False)
    except GithubException as exc:
        return json.dumps({"error": f"GitHub API error: {exc.status} {exc.data}"}, ensure_ascii=False)


class ListUserReposInput(BaseModel):
    username: str = Field(description="GitHub username")
    limit: int = Field(default=5, ge=1, le=20, description="Max repos to return")


@tool(args_schema=ListUserReposInput)
def list_user_repos(username: str, limit: int = 5, *, settings: Settings | None = None) -> str:
    """List a user's repositories sorted by last update (their most recently active repos)."""
    try:
        repos = _client(settings or _default_settings()).get_user(username).get_repos(sort="updated")[:limit]
        results = [
            {
                "full_name": repo.full_name,
                "stars": repo.stargazers_count,
                "language": repo.language,
                "description": repo.description,
                "updated_at": repo.updated_at.isoformat() if repo.updated_at else None,
                "url": repo.html_url,
            }
            for repo in repos
        ]
        return json.dumps({"repos": results}, ensure_ascii=False)
    except GithubException as exc:
        return json.dumps({"error": f"GitHub API error: {exc.status} {exc.data}"}, ensure_ascii=False)


class ListUserEventsInput(BaseModel):
    username: str = Field(description="GitHub username")
    limit: int = Field(default=20, ge=1, le=50, description="Max events to return")


@tool(args_schema=ListUserEventsInput)
def list_user_events(username: str, limit: int = 20, *, settings: Settings | None = None) -> str:
    """List a user's recent public activity: pushes, PRs, issues, reviews (recent first)."""
    try:
        events = _client(settings or _default_settings()).get_user(username).get_events()[:limit]
        results = []
        for ev in events:
            item: dict[str, Any] = {
                "type": ev.type,
                "repo": ev.repo.name if ev.repo else None,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            }
            payload = getattr(ev, "payload", None) or {}
            if ev.type == "PushEvent":
                item["commits"] = [c.get("message", "")[:80] for c in payload.get("commits", [])]
                item["commit_count"] = payload.get("size")
            elif ev.type in ("PullRequestEvent", "IssuesEvent"):
                item["action"] = payload.get("action")
                item["title"] = (payload.get(ev.type[:-5].lower() or "issue") or {}).get("title")
            elif ev.type == "WatchEvent":
                item["action"] = payload.get("action")
            results.append(item)
        return json.dumps({"events": results}, ensure_ascii=False)
    except GithubException as exc:
        return json.dumps({"error": f"GitHub API error: {exc.status} {exc.data}"}, ensure_ascii=False)


_ALL_TOOL_FNS = [
    search_repos,
    get_repo_info,
    list_issues,
    list_pull_requests,
    get_user_profile,
    list_user_repos,
    list_user_events,
]

ALL_TOOLS = list(_ALL_TOOL_FNS)

_default_settings_holder: dict[str, Settings] = {}


def set_default_settings(settings: Settings) -> None:
    """Inject settings into tools; called once at app startup."""
    _default_settings_holder["settings"] = settings


def _default_settings() -> Settings:
    if "settings" not in _default_settings_holder:
        from .config import load_settings

        _default_settings_holder["settings"] = load_settings()
    return _default_settings_holder["settings"]
