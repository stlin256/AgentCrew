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
llm_provider: mock
llm_model: mock
llm_base_url: https://api.openai.com/v1
llm_api_key_env: OPENAI_API_KEY
llm_temperature: 0.2
llm_timeout: 60
```

## JSON Example

```json
{
  "team_config": "data/agent_teams.json",
  "state_dir": "data",
  "call_log_db": "data/call_logs/calls.db",
  "log_level": "INFO",
  "vector_backend": "memory",
  "llm_provider": "openai-responses",
  "llm_model": "gpt-4.1-mini",
  "llm_api_key_env": "OPENAI_API_KEY"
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
| `AGENTCREW_LLM_PROVIDER` | LLM provider: `mock`, `openai`, `openai-responses`, `anthropic`, or `gemini`. |
| `AGENTCREW_LLM_MODEL` | Model name for the selected provider. |
| `AGENTCREW_LLM_BASE_URL` | Optional provider base URL override. |
| `AGENTCREW_LLM_API_KEY_ENV` | Environment variable that contains the provider API key. |
| `AGENTCREW_LLM_TEMPERATURE` | Floating-point generation temperature. |
| `AGENTCREW_LLM_TIMEOUT` | Request timeout in seconds. |

## LLM Providers

AgentCrew supports a provider-neutral LLM interface for task execution and direct prompting.

### Offline / test provider

```yaml
llm_provider: mock
llm_model: mock
```

### OpenAI Chat Completions compatible APIs

Use this for OpenAI-compatible services such as OpenAI chat completions, DeepSeek, OpenRouter, local OpenAI-compatible gateways, and similar APIs.

```yaml
llm_provider: openai
llm_model: gpt-4.1-mini
llm_base_url: https://api.openai.com/v1
llm_api_key_env: OPENAI_API_KEY
```

### OpenAI Responses API

```yaml
llm_provider: openai-responses
llm_model: gpt-4.1-mini
llm_base_url: https://api.openai.com/v1
llm_api_key_env: OPENAI_API_KEY
```

### Anthropic Claude

```yaml
llm_provider: anthropic
llm_model: claude-3-5-sonnet-latest
llm_base_url: https://api.anthropic.com/v1
llm_api_key_env: ANTHROPIC_API_KEY
```

### Google Gemini

```yaml
llm_provider: gemini
llm_model: gemini-1.5-pro
llm_base_url: https://generativelanguage.googleapis.com/v1beta
llm_api_key_env: GEMINI_API_KEY
```

### CLI smoke tests

```bash
AgentCrew llm config
AgentCrew llm prompt "Summarize AgentCrew in one sentence."
AgentCrew task create "Write release notes" --type llm --description "Mention validation results."
```

## Notes

- Unsupported config file extensions raise `ValueError`.
- Missing explicit config paths raise `FileNotFoundError`.
- Unknown keys are ignored so newer config files remain backward-compatible with older runtimes.
