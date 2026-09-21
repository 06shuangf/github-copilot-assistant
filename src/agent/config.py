"""Application configuration loaded from environment variables and .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_GLM_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
DEFAULT_GLM_MODEL = "glm-4.6"


@dataclass(frozen=True)
class Settings:
    """Runtime settings shared by the LLM client and the GitHub tool layer."""

    glm_api_key: str
    glm_base_url: str
    glm_model: str
    github_token: str | None

    @property
    def has_github_token(self) -> bool:
        return bool(self.github_token)


def load_settings(env_file: Path | None = None) -> Settings:
    """Load settings from an env file plus the process environment.

    GLM_API_KEY is required; GITHUB_TOKEN is optional (anonymous GitHub
    access still works for public data, with lower rate limits).
    """
    load_dotenv(env_file or PROJECT_ROOT / ".env", override=False)

    api_key = (os.getenv("GLM_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError(
            "GLM_API_KEY is not set. Copy .env.example to .env and fill in "
            "your key from https://open.bigmodel.cn/."
        )

    return Settings(
        glm_api_key=api_key,
        glm_base_url=(os.getenv("GLM_BASE_URL") or DEFAULT_GLM_BASE_URL).strip(),
        glm_model=(os.getenv("GLM_MODEL") or DEFAULT_GLM_MODEL).strip(),
        github_token=(os.getenv("GITHUB_TOKEN") or "").strip() or None,
    )
