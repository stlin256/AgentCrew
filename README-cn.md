# AgentCrew | 企业级多 Agent 协作框架

AgentCrew 是一个面向企业级任务协作的多 Agent 框架。它围绕任务执行、消息通信、状态跟踪、团队角色和自我迭代闭环构建，目标是在可审计、可验证、可回滚的前提下，让 Agent 团队持续演化。

## 核心特性

| 能力 | 说明 |
| --- | --- |
| 多 Agent 团队 | 支持项目经理、架构师、开发、测试、文档等角色协作。 |
| 任务编排 | 支持任务创建、分配、执行、状态查询和统计。 |
| 消息通信 | 提供 Agent 间消息投递、收件箱和未读消息管理。 |
| 运行时上下文 | 可将演化后的角色、提示词和记忆策略注入任务执行。 |
| 记忆管理 | 支持短期、长期和上下文记忆，并可通过策略控制保留和总结。 |
| 自我演化闭环 | 支持角色、提示词、记忆策略、架构和代码提案的安全演化流程。 |
| 上游同步保护 | 可生成受保护演化状态快照，辅助从上游 Git 更新代码时保护本地成果。 |

## 适用场景

- 企业内部研发协作自动化。
- 多角色 Agent 任务拆解与执行。
- 自动化代码审查、测试、文档和交付辅助。
- 需要审计记录、验证门禁和回滚策略的 Agent 系统。
- 需要在持续迭代中保留本地演化成果，同时同步上游代码的 Agent 框架。

## 安装

```bash
# 通过 pip 安装
pip install AgentCrew

# 或从源码安装
git clone https://github.com/none-ai/AgentCrew.git
cd AgentCrew
pip install -e .
```

## 快速开始

```python
from AgentCrew.agents import load_teams
from AgentCrew.executor import get_executor
from AgentCrew.communication import get_communication, MessageType

# 1. 加载团队
teams = load_teams("data/agent_teams.json")
team = teams["default"]

# 2. 创建任务
executor = get_executor()
task = executor.create_task(
    title="实现用户登录",
    description="实现用户登录接口和基础验证",
    task_type="development",
)

# 3. 分配任务
executor.assign_task(task.id, "developer")

# 4. 执行任务
result = executor.execute_task(task.id)

# 5. 发送通知
communication = get_communication()
communication.send_message(
    sender="pm",
    receiver="developer",
    content="请补充测试说明",
    msg_type=MessageType.TASK,
)
```

## 自定义 Agent 示例

```python
from AgentCrew.agents import Agent, AgentTeam

class CustomAgent(Agent):
    def __init__(self, name: str, role: str):
        super().__init__(name=name, role=role)

    def process(self, task):
        return {"status": "done", "message": f"Processed {task.title}"}

team = AgentTeam("custom-team", "自定义团队")
team.add_agent(CustomAgent("Developer-A", "developer"))

status = team.get_status()
print(status)
```

## 架构概览

AgentCrew 的核心由以下模块组成：

```text
AgentCrew/
├── agents/              # Agent 和团队定义
├── communication/       # 消息总线与收件箱
├── executor.py          # 任务创建、分配、执行与统计
├── memory/              # 记忆管理与策略应用
├── evolution/           # 自我演化域模型、流水线、评分、推荐、报告
├── config.py            # 运行时配置加载
└── cli.py               # 命令行入口
```

### 系统工作流

```mermaid
flowchart TD
    A[创建任务] --> B[分配给 Agent]
    B --> C[构建运行时上下文]
    C --> D[执行任务]
    D --> E[记录状态与结果]
    E --> F[消息通知与后续动作]
```

### 自我演化工作流

```mermaid
flowchart TD
    A[应用报告] --> B[评分]
    B --> C[推荐下一步]
    C --> D[生成 follow-up 提案]
    D --> E[人工或策略审批]
    E --> F[应用变更]
    F --> G[验证门禁]
    G --> H{通过?}
    H -->|是| I[记录成功报告]
    H -->|否| J[回滚并记录失败报告]
    I --> A
    J --> A
```

## CLI 快速检查

```bash
AgentCrew version
AgentCrew teams
AgentCrew task create "示例任务" --assignee Developer-A
AgentCrew task stats --json
```

完整命令说明见 [`docs/CLI.md`](docs/CLI.md)，兼容性与支持性路线图见 [`docs/ITERATION_PLAN.md`](docs/ITERATION_PLAN.md)。

## 自我演化闭环

AgentCrew 提供受保护的自我演化流程，可在不绕过审查门禁的前提下演化角色定义、系统/角色提示词、记忆策略、架构计划和代码提案。

```bash
AgentCrew evolve status
AgentCrew evolve snapshot
AgentCrew evolve score
AgentCrew evolve recommend
AgentCrew evolve follow-up --max-proposals 2
AgentCrew evolve loop --max-followups 2
```

`evolve loop` 会执行一次安全的自治循环：验证工作区、评分最近的提案应用报告、推荐下一步动作，并生成缺失的 follow-up 提案。它不会自动批准或应用变更。

`evolve snapshot` 会对受保护的本地演化状态生成指纹，便于从上游 Git 更新代码前后比对，确认本地自演化成果没有被意外破坏。

完整流程见 [`docs/SELF_EVOLUTION_LOOP.md`](docs/SELF_EVOLUTION_LOOP.md)。

## 开发检查

```bash
python -m compileall -q AgentCrew
python -m pytest
```

CI 会在 Windows、Linux、macOS 上针对 Python 3.10-3.13 运行同类检查。

## 配置与错误处理

- 配置文件和环境变量覆盖说明见 [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md)。
- 错误处理约定见 [`docs/ERROR_HANDLING.md`](docs/ERROR_HANDLING.md)。
- 自我演化闭环说明见 [`docs/SELF_EVOLUTION_LOOP.md`](docs/SELF_EVOLUTION_LOOP.md)。

## LLM 配置

AgentCrew 支持统一的 LLM Provider 配置，可选择离线 mock、OpenAI Chat Completions 兼容接口、OpenAI Responses API、Anthropic Claude 和 Google Gemini。

```yaml
llm_provider: openai-responses
llm_model: gpt-4.1-mini
llm_base_url: https://api.openai.com/v1
llm_api_key_env: OPENAI_API_KEY
llm_temperature: 0.2
llm_timeout: 60
```

常用环境变量：

```powershell
$env:OPENAI_API_KEY="你的 OpenAI Key"
$env:ANTHROPIC_API_KEY="你的 Anthropic Key"
$env:GEMINI_API_KEY="你的 Gemini Key"
```

直接测试 LLM：

```bash
AgentCrew llm config
AgentCrew llm prompt "用一句话介绍 AgentCrew"
AgentCrew task create "写一份发布说明" --type llm --description "提到验证结果"
```

## OpenClaw 快捷安装

OpenClaw 可以直接通过仓库地址安装 AgentCrew：

```text
https://github.com/stlin256/AgentCrew.git
```

仓库根目录的 `openclaw.plugin.json` 会指向 `openclaw_plugin/index.js` 和 `openclaw_plugin/install.js`。安装器会自动执行 editable Python 安装、验证 CLI 与 LLM 配置，并初始化演化资产，让 OpenClaw 安装后即可调用 AgentCrew。

手动验证：

```bash
node openclaw_plugin/install.js
node openclaw_plugin/index.js agentcrew.version
```

更多命令见 [`openclaw_plugin/README.md`](openclaw_plugin/README.md)。

## 团队角色

| 角色 | 代码 | 职责 |
| --- | --- | --- |
| 项目经理 | `pm` | 任务拆解、进度跟踪、结果汇总。 |
| 架构师 | `architect` | 系统设计、技术选型、架构审查。 |
| 开发工程师 | `developer` | 代码实现、功能开发、问题修复。 |
| 测试工程师 | `qa` | 测试用例、验证门禁、回归检查。 |
| 技术文档工程师 | `techwriter` | 文档编写、说明整理、变更记录。 |

## 贡献指南

欢迎提交 Pull Request。建议流程：

1. Fork 本项目。
2. 创建功能分支：`git checkout -b feature/amazing-feature`。
3. 提交更改：`git commit -m "Add amazing feature"`。
4. 推送分支：`git push origin feature/amazing-feature`。
5. 打开 Pull Request。

更多说明见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

## 开源协议

本项目基于 MIT 协议开源，详见 [`LICENSE`](LICENSE)。

## 支持项目

如果你喜欢 AgentCrew，欢迎 Star、Fork、提交 Issue 或参与 Discussions。

- GitHub: https://github.com/none-ai/AgentCrew
- Sponsor: https://github.com/sponsors/none-ai
- Buy Me A Coffee: https://buymeacoffee.com/stlin256sclaw

Made with ❤️ by [stlin256](https://github.com/stlin256)
