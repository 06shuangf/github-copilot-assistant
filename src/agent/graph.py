"""Agent graph: a ReAct loop over GLM with GitHub tools."""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langgraph.prebuilt import create_react_agent

from .config import Settings
from .github_tools import ALL_TOOLS, set_default_settings

SYSTEM_PROMPT = """\
You are a GitHub assistant that answers questions about repositories, issues, \
pull requests, and users by calling the available GitHub tools.

Rules:
- Always ground answers in tool results; never invent repo names, numbers, or dates.
- Call tools with exact arguments (full 'owner/repo' names, exact usernames).
- If a tool returns an error, explain it plainly and suggest what the user could fix.
- Answer in the user's language (Chinese questions get Chinese answers).
- Keep answers concise; use short lists for multiple items and cite repo/issue numbers.\
"""


def build_chat_model(settings: Settings) -> BaseChatModel:
    """Create a ChatOpenAI client pointed at the GLM OpenAI-compatible endpoint."""
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.glm_model,
        api_key=settings.glm_api_key,
        base_url=settings.glm_base_url,
        temperature=0.1,
        streaming=True,
    )


def build_agent(settings: Settings | None = None):
    """Build the ReAct agent graph (LangGraph) with GitHub tools bound."""
    if settings is not None:
        set_default_settings(settings)

    model = build_chat_model(settings) if settings is not None else build_chat_model_from_env()
    return create_react_agent(
        model=model,
        tools=ALL_TOOLS,
        prompt=SystemMessage(content=SYSTEM_PROMPT),
    )


def build_chat_model_from_env() -> BaseChatModel:
    from .config import load_settings

    return build_chat_model(load_settings())
