# AgentCrew Configuration

AgentCrew supports lightweight runtime configuration through defaults, YAML/JSON files, and environment variables.

## Precedence

Configuration values are resolved in this order:

1. Built-in defaults
2. Config file values
3. Environment variable overrides

## Config Discovery

`load_config()` checks `AGENTCREW_CONFIG` first. If it is not set, the current directory is searched for:

- `agentcrew.yaml`
- `agentcrew.yml`
- `agentcrew.json`

You can also pass an explicit path:

```python
from AgentCrew import load_config

config = load_config("agentcrew.yaml")
print(config.to_dict())
```

## YAML Example

```yaml
team_config: data/agent_teams.json
state_dir: data
call_log_db: data/call_logs/calls.db
log_level: INFO
vector_backend: memory
```

## JSON Example

```json
{
  "team_config": "data/agent_teams.json",
  "state_dir": "data",
  "call_log_db": "data/call_logs/calls.db",
  "log_level": "INFO",
  "vector_backend": "memory"
}
```

## Environment Variables

| Variable | Description |
| --- | --- |
| `AGENTCREW_CONFIG` | Explicit config file path. |
| `AGENTCREW_TEAM_CONFIG` | Agent team JSON path. |
| `AGENTCREW_STATE_DIR` | Base state directory. |
| `AGENTCREW_CALL_LOG_DB` | SQLite call log database path. |
| `AGENTCREW_LOG_LEVEL` | Runtime log level. |
| `AGENTCREW_VECTOR_BACKEND` | Memory vector backend name. |

## Notes

- Unsupported config file extensions raise `ValueError`.
- Missing explicit config paths raise `FileNotFoundError`.
- Unknown keys are ignored so newer config files remain backward-compatible with older runtimes.
