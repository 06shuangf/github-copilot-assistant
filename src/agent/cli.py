"""Interactive CLI chat with tool-call visibility."""

from __future__ import annotations

from langchain_core.messages import HumanMessage, ToolMessage

from .config import load_settings
from .github_tools import set_default_settings
from .graph import build_agent

HELP_TEXT = """\
命令:
  /help   显示本帮助
  /reset  清空对话历史
  /exit   退出
"""


def main() -> None:
    settings = load_settings()
    set_default_settings(settings)
    agent = build_agent(settings)
    auth_note = "已认证" if settings.has_github_token else "匿名（仅公共数据，速率较低）"
    print(f"GitHub 助手已就绪（模型: {settings.glm_model}，GitHub: {auth_note}）")
    print(HELP_TEXT)

    state: list = []
    while True:
        try:
            question = input("你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break
        if not question:
            continue
        if question == "/exit":
            print("再见！")
            break
        if question == "/help":
            print(HELP_TEXT)
            continue
        if question == "/reset":
            state = []
            print("（对话已清空）")
            continue

        print("助手: ", end="")
        try:
            result = agent.invoke({"messages": state + [HumanMessage(content=question)]})
            new_messages = result["messages"][len(state):]
            state = result["messages"]

            for m in new_messages:
                if isinstance(m, ToolMessage):
                    print(f"\n  ⚙ 已查询 {m.name}")
            reply = next(
                (m.content for m in reversed(new_messages) if hasattr(m, "content") and m.content),
                None,
            )
            print(reply if reply else "（无回复）")
        except Exception as exc:  # noqa: BLE001 - CLI must keep running on any tool/LLM error
            print(f"\n[出错] {exc}")
            print("请稍后重试，或用 /reset 清空对话。")


if __name__ == "__main__":
    main()
