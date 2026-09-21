"""Live smoke test against the real GitHub API (marked, excluded by default).

Run with: pytest -m live
Requires network; works without GITHUB_TOKEN (anonymous rate limits apply).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.config import Settings, load_settings  # noqa: E402
from agent.github_tools import (  # noqa: E402
    get_repo_info,
    get_user_profile,
    set_default_settings,
)

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def settings() -> Settings:
    """Reuse .env when present; otherwise anonymous GitHub access is enough."""
    try:
        s = load_settings()
    except RuntimeError:
        s = Settings(glm_api_key="", glm_base_url="", glm_model="", github_token=None)
    set_default_settings(s)
    return s


def test_get_repo_info(settings):
    raw = get_repo_info.invoke({"full_name": "langchain-ai/langgraph"})
    data = json.loads(raw)
    assert data["full_name"] == "langchain-ai/langgraph"
    assert data["stars"] > 0


def test_get_user_profile(settings):
    raw = get_user_profile.invoke({"username": "torvalds"})
    data = json.loads(raw)
    assert data["login"] == "torvalds"
    assert data["public_repos"] > 0
