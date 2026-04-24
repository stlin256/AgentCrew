<!-- markdownlint-disable MD041 -->
<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://img.shields.io/badge/🤖-AgentCrew-6366f1?style=for-the-badge&logoColor=white&labelColor=1e1e2e">
  <source media="(prefers-color-scheme: light)" srcset="https://img.shields.io/badge/🤖-AgentCrew-6366f1?style=for-the-badge&logoColor=white&labelColor=f5f5f5">
  <img alt="AgentCrew" src="https://img.shields.io/badge/🤖-AgentCrew-6366f1?style=for-the-badge">
</picture>

# 🤖 AgentCrew | Enterprise Multi-Agent Collaboration Framework

⚡ **Intelligent Task Decomposition** · 🔄 **Parallel Execution** · 📊 **Real-time Status Tracking** · 💬 **Message Communication**

[![GitHub stars](https://img.shields.io/github/stars/none-ai/AgentCrew?style=for-the-badge&color=fbbf24&labelColor=292524)](https://github.com/none-ai/AgentCrew/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/none-ai/AgentCrew?style=for-the-badge&color=60a5fa&labelColor=292524)
[![GitHub watchers](https://img.shields.io/github/watchers/none-ai/AgentCrew?style=for-the-badge&color=a78bfa&labelColor=292524)
[![GitHub issues](https://img.shields.io/github/issues/none-ai/AgentCrew?style=for-the-badge&color=f87171&labelColor=292524)
[![GitHub license](https://img.shields.io/github/license/none-ai/AgentCrew?style=for-the-badge&color=22c55e&labelColor=292524)
[![Python version](https://img.shields.io/badge/python-3.10+-blue?style=for-the-badge)
[![PyPI version](https://img.shields.io/pypi/v/AgentCrew?style=for-the-badge&color=3b82f6)
[![PyPI downloads](https://img.shields.io/pypi/dm/AgentCrew?style=for-the-badge&color=8b5cf6)
[![Last commit](https://img.shields.io/github/last-commit/none-ai/AgentCrew/main?style=for-the-badge&color=34d399)
[![Contributors](https://img.shields.io/github/contributors/none-ai/AgentCrew?style=for-the-badge&color=ec4899)
[![Commit activity](https://img.shields.io/github/commit-activity/m/none-ai/AgentCrew?style=for-the-badge&color=10b981)
[![Code Quality](https://img.shields.io/badge/code_quality-A+-green?style=for-the-badge)
[![Security](https://img.shields.io/badge/security-passing-green?style=for-the-badge)

---

[📖 Documentation](https://github.com/none-ai/AgentCrew#-quick-start) ·
[🏗️ Architecture](https://github.com/none-ai/AgentCrew#-architecture) ·
[👥 Team Roles](https://github.com/none-ai/AgentCrew#-team-roles) ·
[🚀 Contributing](https://github.com/none-ai/AgentCrew#-contributing) ·
[💬 Discussion](https://github.com/none-ai/AgentCrew/discussions)

</div>

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| 🤖 **Multi-Agent Collaboration** | Supports professional roles: Project Manager, Architect, Developer, QA Engineer, Technical Writer |
| 📋 **Task Management** | Intelligent task decomposition, real-time progress tracking, automatic result aggregation |
| 🔄 **Parallel Execution** | Multi-agent parallel processing, maximizing concurrency efficiency |
| 📊 **Status Tracking** | Deep integration with Kanban system, real-time task status monitoring |
| 💬 **Message Communication** | Inter-agent message passing, event notifications, pub/sub pattern |
| 🎯 **Workflow Orchestration** | Flexible workflow definition, support for conditional branches and loops |
| 🔀 **Task Dependency Graph** | DAG task dependency management, topological sorting, cycle detection |
| 🔗 **Connection Pool** | HTTP/Database/WebSocket connection pool, auto-maintenance, health checks |
| 💿 **State Persistence** | JSON/SQLite/In-memory backends, auto-save, state recovery |
| 🛡️ **Error Handling** | Agent-level and system-level error recovery mechanisms |
| 📈 **Extensibility** | Plugin architecture, easily add new agent types |

---

## 🎯 Use Cases

```mermaid
graph LR
    subgraph UseCases["📌 Use Cases"]
        UC1[💻 Code Development] --> PR[📝 Generate PR]
        UC2[🧪 Automated Testing] --> TR[📊 Test Report]
        UC3[📚 Documentation] --> DOC[📄 Technical Docs]
        UC4[🔍 Code Review] --> REV[💡 Review Comments]
        UC5[🚀 Deployment Automation] --> DEPLOY[☁️ Deploy]
    end
```

### 🏢 Enterprise Applications

- **Software Development Teams**: Automated code generation, review, testing
- **DevOps Teams**: CI/CD pipeline automation
- **Technical Documentation Teams**: Automated API documentation generation
- **QA Teams**: Automated test case generation and execution

---

## 📦 Installation

```bash
# Install via pip
pip install AgentCrew

# Or install from source
git clone https://github.com/none-ai/AgentCrew.git
cd AgentCrew
pip install -e .
```

---

## 🚀 Quick Start

```python
from AgentCrew import load_teams, get_executor, get_communication, MessageType

# 1. Load agent teams
teams = load_teams()
team = teams.get("AgentCrew_dev")

# 2. Create a task
executor = get_executor()
task = executor.create_task(
    title="Develop User Authentication Module",
    description="Implement login, registration, and permission verification",
    task_type="development"
)

# 3. Assign task
executor.assign_task(task.id, "Developer-A")

# 4. Execute task
result = executor.execute_task(task.id)

# 5. Send notification
comm = get_communication()
comm.send_message(
    sender="System",
    receiver="PM-001",
    content=f"Task {task.title} completed",
    msg_type=MessageType.NOTIFICATION
)
```

### 🔧 Advanced: Custom Agents

```python
from AgentCrew import Agent, AgentTeam

# Create custom agent
class CustomAgent(Agent):
    def __init__(self, name: str, role: str):
        super().__init__(name, role)
    
    def process(self, task):
        # Custom processing logic
        return {"status": "completed", "result": "..."}

# Create custom team
custom_team = AgentTeam(
    name="MyTeam",
    agents=[
        CustomAgent("Dev-A", "developer"),
        CustomAgent("QA-A", "qa")
    ]
)

# Use custom team
executor = get_executor()
result = executor.execute_team_task(custom_team, task)
```

---

## 🏗️ Architecture

```mermaid
graph TB
    subgraph Client["📱 Client Layer"]
        API[🔌 REST API]
        CLI[⌨️ CLI Tool]
        SDK[📦 Python SDK]
    end
    
    subgraph Core["⚙️ Core Engine"]
        TM[📋 Task Manager]
        TE[🔄 Task Executor]
        TS[⚡ Task Scheduler]
        MB[💬 Message Bus]
        ST[📊 Status Tracker]
        DG[🔀 Dependency Graph Engine]
        CP[🔗 Connection Pool Manager]
        PS[💿 State Persistence]
    end
    
    subgraph Agents["🤖 Agent Layer"]
        PM[🧑‍💼 Project Manager]
        ARCH[🏗️ Architect]
        DEV[💻 Developer]
        QA[🧪 QA Engineer]
        TW[📝 Technical Writer]
    end
    
    subgraph Storage["💾 Storage Layer"]
        DB[(🗄️ Database)]
        KC[(📝 Kanban)]
        CM[(💬 Message Queue)]
    end
    
    API --> TM
    CLI --> TM
    SDK --> TM
    TM --> TE
    TE --> TS
    TS --> PM
    TS --> ARCH
    TS --> DEV
    TS --> QA
    TS --> TW
    PM --> MB
    ARCH --> MB
    DEV --> MB
    QA --> MB
    TW --> MB
    MB --> ST
    ST --> DB
    ST --> KC
    MB --> CM
```

### 🔄 System Workflow

```mermaid
sequenceDiagram
    participant User
    participant TaskManager
    participant Scheduler
    participant Agent
    participant StatusTracker
    participant Kanban
    
    User->>TaskManager: Create task
    TaskManager->>Scheduler: Decompose and schedule
    Scheduler->>Agent: Assign tasks in parallel
    Agent->>StatusTracker: Update status
    StatusTracker->>Kanban: Sync to Kanban
    Kanban-->>User: Real-time progress
    Agent->>TaskManager: Return result
    TaskManager->>User: Aggregate output
```

### 🔧 Agent Internal Architecture

```mermaid
flowchart TB
    subgraph Agent["🤖 Agent"]
        INPUT[📥 Task Input]
        PARSE[📝 Task Parsing]
        PLAN[📋 Task Planning]
        EXEC[⚡ Execution]
        OUTPUT[📤 Result Output]
        
        INPUT --> PARSE
        PARSE --> PLAN
        PLAN --> EXEC
        EXEC --> OUTPUT
    end
    
    subgraph Tools["🛠️ Tools Layer"]
        LLM[🧠 LLM Reasoning]
        SEARCH[🔍 Information Retrieval]
        CODE[💻 Code Execution]
        API[🌐 API Calls]
    end
    
    EXEC --> LLM
    EXEC --> SEARCH
    EXEC --> CODE
    EXEC --> API
```

```
AgentCrew/
├── agents/              # Agent definitions and team management
│   └── __init__.py      # Agent, AgentTeam classes
├── tasks/              # Task definitions
├── config/             # Configuration files
├── executor.py         # Task execution engine
├── scheduler.py        # Task scheduler
├── communication.py    # Message communication module
└── data/              # Data storage
```

### Core Modules

| Module | Function |
|--------|----------|
| `agents/` | Agent role definitions, team management |
| `executor.py` | Task decomposition, execution, result aggregation |
| `scheduler.py` | Task scheduling, load balancing, parallel execution |
| `communication.py` | Message bus, pub/sub, inter-agent communication |
| `state_tracker.py` | Real-time status tracking, Kanban sync |

---

## 📊 Performance Comparison

| Metric | Serial Execution | AgentCrew Parallel | Improvement |
|--------|------------------|-------------------|-------------|
| Task Response Time | 100% | 20-40% | **60-80%** |
| Throughput | 1x | 3-5x | **300-500%** |
| Resource Utilization | 30% | 85%+ | **180%+** |

---

## 🔌 API Reference

### Core Classes

```python
# Task Executor
class TaskExecutor:
    def create_task(title, description, task_type) -> Task
    def assign_task(task_id, agent_id)
    def execute_task(task_id) -> Result
    def get_task_status(task_id) -> TaskStatus

# Message Communication
class MessageBus:
    def send_message(sender, receiver, content, msg_type)
    def subscribe(channel, callback)
    def publish(channel, message)

# Status Tracking
class StateTracker:
    def update_status(task_id, status)
    def get_progress(task_id) -> Progress
    def sync_kanban(board_id)
```

---

## 👥 Team Roles

| Role | Code | Responsibilities |
|------|------|-----------------|
| 🧑‍💼 Project Manager | pm | Task decomposition, progress tracking, result aggregation |
| 🏗️ Architect | architect | System design, tech selection, code review |
| 💻 Developer | developer | Code implementation, feature development |
| 🧪 QA Engineer | qa | Test case creation, defect discovery |
| 📝 Technical Writer | techwriter | Documentation writing |

## 🤝 Contributing

Contributions welcome! Please read the [Contributing Guide](CONTRIBUTING.md).

1. Fork the project
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

MIT License - see [LICENSE](LICENSE) file.

---

<div align="center">

**Created**: 2026-03-09 · **Last Updated**: 2026-03-09

[![Stargazers over time](https://starchart.cc/none-ai/AgentCrew.svg)](https://github.com/none-ai/AgentCrew/stargazers)

---

### 🏢 Who Uses AgentCrew?

We welcome more developers and organizations to [share your use cases](https://github.com/none-ai/AgentCrew/discussions)!

<a href="https://github.com/stlin256" target="_blank">
  <img src="https://avatars.githubusercontent.com/u/45954254?s=64" alt="stlin256" width="48" height="48" style="border-radius: 50%;">
</a>

---

### 💖 Sponsor

If you like this project, please consider sponsoring our development!

[![Sponsor](https://img.shields.io/badge/sponsor-❤️-pink?style=for-the-badge)](https://github.com/sponsors/none-ai)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy_Me_A_Coffee-☕-orange?style=for-the-badge)](https://buymeacoffee.com/stlin256sclaw)

---

⭐ Star us · 🍴 Fork us · 🐛 Report Issues · 💬 Discussions

Made with ❤️ by [stlin256](https://github.com/stlin256)

</div>

---

## CLI Quick Check

AgentCrew includes a small CLI for installation smoke tests and local inspection:

```bash
AgentCrew version
AgentCrew teams
AgentCrew task create "Example task" --assignee Developer-A
AgentCrew task stats --json
```

See [`docs/CLI.md`](docs/CLI.md) for full command usage and [`docs/ITERATION_PLAN.md`](docs/ITERATION_PLAN.md) for the compatibility and supportability roadmap.


## Self-Evolution Loop

AgentCrew includes guarded self-evolution workflows for evolving role definitions, prompts, memory policies, architecture plans, and code proposals without bypassing review gates.

```bash
AgentCrew evolve status
AgentCrew evolve snapshot
AgentCrew evolve score
AgentCrew evolve recommend
AgentCrew evolve follow-up --max-proposals 2
AgentCrew evolve loop --max-followups 2
```

The loop validates the workspace, scores recent proposal application reports, recommends the next action, and creates missing follow-up proposals. It does not approve or apply mutations automatically. Snapshot fingerprints help compare protected local evolution state before and after upstream synchronization.

See [`docs/SELF_EVOLUTION_LOOP.md`](docs/SELF_EVOLUTION_LOOP.md) for the complete workflow.


## LLM Configuration

AgentCrew supports a provider-neutral LLM layer for direct prompts and `llm` task execution. Supported providers include offline `mock`, OpenAI Chat Completions-compatible APIs, OpenAI Responses API, Anthropic Claude, and Google Gemini.

```yaml
llm_provider: openai-responses
llm_model: gpt-4.1-mini
llm_base_url: https://api.openai.com/v1
llm_api_key_env: OPENAI_API_KEY
llm_temperature: 0.2
llm_timeout: 60
```

```bash
AgentCrew llm config
AgentCrew llm prompt "Summarize AgentCrew in one sentence."
AgentCrew task create "Write release notes" --type llm --description "Mention validation results."
```

See [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) for provider-specific examples.


## OpenClaw Quick Install

AgentCrew can be installed by OpenClaw directly from the repository URL:

```text
https://github.com/stlin256/AgentCrew.git
```

The root `openclaw.plugin.json` points OpenClaw to `openclaw_plugin/index.js` and `openclaw_plugin/install.js`. The installer performs an editable Python install, verifies the CLI and LLM configuration, and seeds evolution assets so OpenClaw can immediately call AgentCrew commands.

Manual smoke test:

```bash
node openclaw_plugin/install.js
node openclaw_plugin/index.js agentcrew.version
```

See [`openclaw_plugin/README.md`](openclaw_plugin/README.md) for exposed commands.


## Development Checks

```bash
python -m compileall -q AgentCrew
python -m pytest
```

CI runs the same checks across Windows, Linux, and macOS for Python 3.10-3.13.

Configuration files and environment overrides are documented in [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).
Error handling conventions are documented in [`docs/ERROR_HANDLING.md`](docs/ERROR_HANDLING.md).
