# 架构文档 — GitHub Copilot Assistant

## 1. 系统总览

GitHub Copilot Assistant 是一个 **LangGraph ReAct 单 agent**：用户用自然语言提问，agent 循环地"思考 → 选择工具 → 调用 GitHub API → 观察结果 → 决定继续调工具还是作答"，全程由 GLM 驱动。

```
用户提问 ("langgraph 仓库有多少 star?")
    │
    ▼
┌─────────────────────────────────────────────────────┐
│  LangGraph create_react_agent                      │
│                                                     │
│   ┌──────┐   tool_calls    ┌──────┐   结果   ┌────┐ │
│   │agent │ ──────────────▶ │tools │ ──────▶ │agent│ │   (循环,由模型决定何时停止)
│   │(GLM) │ ◀────────────── │      │          └────┘ │
│   └──────┘                 └──┬───┘                 │
└───────────────────────────────┼─────────────────────┘
                                │ 7 个结构化工具 (LangChain @tool)
                                ▼
                         GitHub REST API (PyGithub)
                                │
                                ▼
                    JSON 结果回传模型 → 组织成中文回答
```

## 2. 三层架构

```
┌───────────────────────────────────────────────┐
│  接口层  cli.py / main.py                     │  会话循环、命令(/help /reset /exit)、
│           pytest -m live 冒烟测试              │  工具调用可视化(⚙ 已查询 xxx)、错误兜底
├───────────────────────────────────────────────┤
│  编排层  graph.py                             │  create_react_agent(GLM, tools, prompt)
│           ReAct 循环: agent ⇄ tools           │  系统提示词约束(基于事实/用户语言/简洁)
├───────────────────────────────────────────────┤
│  工具层  github_tools.py                      │  7 个 @tool, Pydantic 参数校验,
│           config.py                           │  统一 JSON 返回, 错误自解释
└───────────────────────────────────────────────┘
```

**依赖方向自上而下**：接口层只知道 `build_agent()`；编排层不知道具体工具的实现；工具层不知道自己被谁调用。换界面（如换成 Gradio）只动接口层。

## 3. 关键设计决策

### 3.1 工具返回 JSON 而非自然语言（`github_tools.py`）

```python
@tool(args_schema=SearchReposInput)
def search_repos(query: str, limit: int = 5, *, settings=None) -> str:
    """Search GitHub repositories and return name, stars, language, and description."""
    try:
        repos = _client(...).search_repositories(query, sort="stars")[:limit]
        return json.dumps({"repos": [...]}, ensure_ascii=False)   # ← 结构化
    except GithubException as exc:
        return json.dumps({"error": f"GitHub API error: {exc.status} {exc.data}"})
```

理由：数字和日期是 LLM 最容易编造的东西。工具返回 JSON 时，模型的"转述"动作接近填空；返回自然语言时，转述接近改写——前者幻觉率显著更低。错误也走同一条路（`{"error": ...}`），模型拿到错误后能自己向用户解释并建议修正，而不是让异常炸掉会话。

### 3.2 Pydantic `args_schema` 做工具入参契约

每个工具显式声明 `BaseModel` 参数模型（含 `Field(description=...)` 和范围约束如 `ge=1, le=20`）。这决定了模型看到的工具签名描述质量——描述越精确，模型选参越准；范围约束在模型传错值时直接触发可读的校验错误，而不是跑一次浪费配额的 API 调用。

### 3.3 可选认证降级（`config.py`）

`GITHUB_TOKEN` 缺失时自动降级为匿名访问（公共数据 + 低速率限制），启动时明示当前模式。演示场景（面试官 clone 后直接跑）的门槛降到只需一个 GLM key。

### 3.4 Settings 注入而非全局读环境

工具函数留 `settings` 关键字参数，`set_default_settings()` 在启动时注入一次；测试可以显式传 Settings，不依赖进程环境。这让单元测试（`test_unit.py`）完全离线、确定。

### 3.5 工具选择：为什么是这 7 个

按"用户问题 → 所需数据"的最短路径设计，刻意覆盖四类查询而不贪多：

| 类别 | 工具 | 典型问题 |
|---|---|---|
| 发现 | `search_repos` | "找几个高星 Python 爬虫框架" |
| 仓库详情 | `get_repo_info` / `list_issues` / `list_pull_requests` | "这仓库开着哪些 issue" |
| 用户资料 | `get_user_profile` / `list_user_repos` | "这人是谁、有哪些仓库" |
| 用户动态 | `list_user_events` | "他最近在干嘛" |

`list_user_events` 里对 PushEvent/PullRequestEvent 等做了载荷裁剪（只留 commit 消息前 80 字符、标题、动作），避免把原始 payload 整个塞进上下文——上下文预算是 agent 系统里最贵的资源之一。

## 4. 数据流示例

问 "torvalds 最近有什么活动？" 的一次执行轨迹：

```
1. agent(GLM) 思考: 需要 torvalds 的动态 → 发起 tool_call list_user_events(username="torvalds")
2. tools 节点执行: PyGithub 拉取 events, 裁剪载荷, 返回 JSON {"events": [...]}
3. agent(GLM) 观察: 数据足够 → 不再调用工具, 生成中文回答
   (若数据不够, 会继续发起下一个 tool_call, 如 get_user_profile)
4. cli.py 打印: ⚙ 已查询 list_user_events + 最终回答
```

停止时机完全由模型决定（ReAct 范式）；`create_react_agent` 内部处理 agent↔tools 的消息拼接循环。

## 5. 测试策略

| 层 | 测试 | 是否联网 |
|---|---|---|
| 配置 | `.env` 解析、缺 key 报错信息、Settings 字段 | 否 |
| 工具 | 7 个工具注册齐全、`_pr_to_dict` 结构与 JSON 可序列化 | 否 |
| 真实 API | `get_repo_info`/`get_user_profile` 对真实仓库/用户的返回（`pytest -m live`，默认排除） | 是 |

分层原则：默认套件必须离线、秒级、确定性；联网测试显式标记、按需运行（匿名限速也能过）。

## 6. 与 Mini Dev Team 的关系

两个项目构成 agent 工程的两类核心能力的对照：

| 维度 | 本项目（单 agent） | Mini Dev Team（多 agent） |
|---|---|---|
| 核心问题 | 模型如何**正确使用工具** | 多个角色如何**协作与自我修复** |
| 编排 | `create_react_agent`（预置 ReAct 循环） | 手写 `StateGraph`（条件边 + 打回循环） |
| 反馈信号 | 工具返回的数据 | 沙箱 pytest 的客观 pass/fail |
| 共享模式 | GLM 经 OpenAI 兼容接口接入；`.env` 约定；结构化输出 + 容错解析 | 同左 |

## 7. 演进方向

1. **流式输出**：`stream_mode="messages"` 逐 token 渲染（CLI 已留位，接 Gradio 时一并做）。
2. **速率限制处理**：PyGithub 的 `RateLimitExceededException` 目前走通用错误路径，可加自动等待重试。
3. **缓存**：同一会话内重复查询同一仓库可缓存 `get_repo_info` 结果，省配额。
4. **工具扩展**：`get_file_content`（读仓库文件）、`search_code`（代码搜索）是呼声最高的两个候选。
