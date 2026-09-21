# GitHub Copilot Assistant

一个基于 **GLM + LangGraph** 的单 Agent 应用：用自然语言查询 GitHub 仓库、Issue、PR 和用户动态，Agent 自动决定调用哪些 GitHub 工具并以中文/英文回答。

> 单 Agent 示例（LangGraph ReAct + 工具调用）。姊妹项目 `mini-dev-team`（多 Agent 开发团队）见：https://github.com/06shuangf/mini-dev-team
> 架构细节与设计决策：[ARCHITECTURE.md](ARCHITECTURE.md)

## 它能做什么

直接像聊天一样提问，Agent 自己挑工具、取数据、组织答案：

- "langgraph 这个仓库有多少 star？最近在做什么？"
- "torvalds 最近有什么公开活动？"
- "帮我找几个 stars 超过 1000 的 Python 爬虫框架"
- "langchain-ai/langgraph 目前开着哪些 issue？"

## 架构

```
用户提问
   │
   ▼
┌─────────────────────────────┐
│  LangGraph ReAct Agent      │
│  (GLM-4.6 via OpenAI API)   │
│                             │
│  循环: 思考 → 调工具 → 观察  │
└──────────┬──────────────────┘
           │ 7 个 GitHub 工具 (PyGithub)
           ▼
   GitHub REST API
```

- **模型接入**：智谱 GLM 的 OpenAI 兼容接口（`langchain-openai` + 自定义 `base_url`）
- **Agent 框架**：LangGraph `create_react_agent`（agent ↔ tools 循环图）
- **工具层**：PyGithub 封装为 7 个结构化工具，全部返回 JSON，保证答案可溯源

### 工具清单

| 工具 | 功能 |
|---|---|
| `search_repos` | 按关键词/语言/star 数搜索仓库 |
| `get_repo_info` | 单仓库详情（star、fork、topic、默认分支等） |
| `list_issues` | 列出仓库最近的 issue |
| `list_pull_requests` | 列出仓库最近的 PR |
| `get_user_profile` | 用户资料（粉丝、公司、简介等） |
| `list_user_repos` | 用户最近活跃的仓库 |
| `list_user_events` | 用户最近公开动态（push/PR/issue/review） |

## 快速开始

```bash
# 1. 克隆并进入
cd github-copilot-assistant

# 2. 创建虚拟环境并安装依赖
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt

# 3. 配置密钥
copy .env.example .env        # 然后编辑 .env 填入以下两项
```

`.env` 需要的字段：

| 变量 | 必填 | 说明 |
|---|---|---|
| `GLM_API_KEY` | ✅ | 智谱 API key，从 https://open.bigmodel.cn/ 获取 |
| `GITHUB_TOKEN` | 可选 | GitHub Personal Access Token；不填则匿名访问（仅公共数据，速率较低） |

```bash
# 4. 启动聊天
python -m agent.main
```

## 测试

```bash
pytest                 # 单元测试（离线，4 个）
pytest -m live -v      # 真实 GitHub API 冒烟测试（需联网，2 个）
```

## 项目结构

```
src/agent/
├── config.py        # 环境变量与 .env 加载、Settings 数据类
├── github_tools.py  # PyGithub → LangChain 工具层（7 个工具）
├── graph.py         # LangGraph ReAct Agent + GLM 客户端
├── cli.py           # 交互式命令行聊天
└── main.py          # 入口: python -m agent.main
tests/
├── test_unit.py         # 离线单元测试
└── test_live_github.py  # 真实 API 冒烟测试（pytest -m live）
```

## 设计要点

- **结构化工具输出**：所有工具返回 JSON 而非自然语言，模型引用数字和日期时不会凭空编造
- **可选认证降级**：没有 GitHub token 也能跑（匿名访问公共数据），演示门槛低
- **错误自解释**：GitHub API 错误以 JSON 返回给模型，由它向用户转述原因和建议
- **温度 0.1**：问答场景优先准确性
