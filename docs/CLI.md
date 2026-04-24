# AgentCrew CLI

AgentCrew ships a lightweight command line interface for smoke testing local installs and inspecting the in-process SDK primitives.

## Install

```bash
pip install -e .
```

The package exposes the `AgentCrew` console script through `pyproject.toml`.

## Commands

### Version

```bash
AgentCrew version
AgentCrew version --json
```

### Teams

List the default team or a custom JSON team configuration:

```bash
AgentCrew teams
AgentCrew teams --config data/agent_teams.json --json
```

### Tasks

Create, list, inspect, run, and summarize tasks:

```bash
AgentCrew task create "Implement auth" --description "Login and registration" --assignee Developer-A
AgentCrew task list
AgentCrew task show task-1234abcd
AgentCrew task run task-1234abcd
AgentCrew task stats --json
```

Task state is currently process-local. Use the Python SDK persistence layer when durable task storage is required.

### Messages

Send a message and inspect an agent inbox:

```bash
AgentCrew message send Developer-A PM-001 "Task is ready" --type notification
AgentCrew message inbox PM-001
AgentCrew message inbox PM-001 --unread --json
```

## Compatibility Notes

- All commands support Windows, Linux, and macOS path conventions.
- `--json` uses UTF-8 JSON output with `ensure_ascii=False` for readable multilingual content.
- Call logs default to platform-safe user state directories and can be overridden with `AGENTCREW_CALL_LOG_DB`.
