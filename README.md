# GitHub Copilot Assistant

一个交互式的自然语言 GitHub 查询助手。用户提出问题后，LangGraph ReAct 代理可选择只读查询工具获取仓库、Issue、Pull Request 或用户资料，再由 GLM 组织回答；它不是代码编辑或自主开发代理。

## 快速开始

以下命令在 Windows 命令提示符中执行，先进入本项目根目录：

```bat
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

在 `.env` 中填写必需的 `GLM_API_KEY`。`GITHUB_TOKEN` 可选；不配置时只能匿名查询公开数据，GitHub 速率限制也更低。启动时先进入 `src`，以便 Python 找到 `agent` 包：

```bat
cd src
..\.venv\Scripts\python -m agent.main
```

在交互界面输入自然语言问题；`/help` 查看命令、`/reset` 清空当前对话、`/exit` 退出。界面会展示所调用的工具。

## 查询范围与边界

- 使用 PyGithub 封装七个只读工具：`search_repos`、`get_repo_info`、`list_issues`、`list_pull_requests`、`get_user_profile`、`list_user_repos`、`list_user_events`。
- 代理通过 GLM 的 OpenAI-compatible 接口调用模型；默认模型为 `glm-4.6`，可参照 `.env.example` 配置。
- 查询依赖 GitHub 可访问性、权限和速率限制；生成的文字仍可能出错，应核对关键结论与原始数据。不提供创建、修改或删除 GitHub 内容的工具。

实现细节见 [ARCHITECTURE.md](ARCHITECTURE.md)。离线单元测试可从项目根目录运行 `.\.venv\Scripts\python -m pytest -q tests/test_unit.py -m "not live"`；不要把这与需要访问真实 GitHub 的线上测试混为一谈。
