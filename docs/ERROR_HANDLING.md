# Error Handling

AgentCrew exposes a small public exception hierarchy so applications can catch framework failures without depending on implementation details.

## Base Error

```python
from AgentCrew import AgentCrewError

try:
    ...
except AgentCrewError as exc:
    handle_agentcrew_failure(exc)
```

## Public Exceptions

| Exception | Use case |
| --- | --- |
| `AgentCrewError` | Base class for public framework exceptions. |
| `AgentCrewConfigError` | Config files are missing, unsupported, or invalid. |
| `AgentCrewTaskError` | Task creation, lookup, transition, or execution failures. |
| `AgentCrewPersistenceError` | State backend read/write failures. |
| `AgentCrewCommunicationError` | Message sending, receiving, or routing failures. |

## Current Integration

`AgentCrewConfigError` is used by `load_config()` for invalid configuration inputs. Other exception types are exported for downstream code and future module integration.

```python
from AgentCrew import AgentCrewConfigError, load_config

try:
    config = load_config("agentcrew.toml")
except AgentCrewConfigError as exc:
    print(f"Invalid configuration: {exc}")
```
