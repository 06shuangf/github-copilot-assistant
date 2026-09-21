"""Unit tests that need no network and no API key."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.config import Settings, load_settings  # noqa: E402
from agent.github_tools import ALL_TOOLS, _pr_to_dict  # noqa: E402


def test_settings_loads_from_env_file(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text(
        "GLM_API_KEY=test-key\nGLM_MODEL=glm-4-flash\nGITHUB_TOKEN=ghp_test\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("GLM_API_KEY", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    s = load_settings(env)
    assert s.glm_api_key == "test-key"
    assert s.glm_model == "glm-4-flash"
    assert s.has_github_token


def test_settings_requires_api_key(tmp_path, monkeypatch):
    monkeypatch.delenv("GLM_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GLM_API_KEY"):
        load_settings(tmp_path / "missing.env")


def test_seven_tools_registered():
    names = {t.name for t in ALL_TOOLS}
    assert names == {
        "search_repos",
        "get_repo_info",
        "list_issues",
        "list_pull_requests",
        "get_user_profile",
        "list_user_repos",
        "list_user_events",
    }


class _FakePR:
    number = 1
    title = "Add feature"
    state = "open"
    draft = False
    review_comments = 2
    additions = 10
    deletions = 3
    html_url = "https://github.com/o/r/pull/1"

    class user:  # noqa: N801
        login = "alice"

    created_at = datetime(2026, 9, 1, tzinfo=timezone.utc)
    merged_at = None


def test_pr_to_dict_shape():
    d = _pr_to_dict(_FakePR())
    assert d["number"] == 1
    assert d["author"] == "alice"
    assert d["merged_at"] is None
    json.dumps(d)  # must be JSON-serializable
