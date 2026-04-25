# AgentCrew OpenClaw Plugin

This directory lets OpenClaw install and use AgentCrew directly from the repository URL:

```bash
https://github.com/stlin256/AgentCrew.git
```

The repository root includes `openclaw.plugin.json`, so OpenClaw can discover the plugin entry and run the installer after cloning the repo.

If OpenClaw runs in a restricted shell that cannot discover Python, set `AGENTCREW_PYTHON` to the full Python executable path before invoking plugin commands.

## What the installer does

`openclaw_plugin/install.js`:

1. Detects Python (`AGENTCREW_PYTHON`, `python3`, `python`, or `py`).
2. Runs `python -m pip install -e <repo-root>`.
3. Verifies `python -m AgentCrew version --json`.
4. Verifies `python -m AgentCrew llm config --json`.
5. Seeds evolution assets with `python -m AgentCrew evolve assets --seed --json`.

## Commands exposed to OpenClaw

- `agentcrew.install`
- `agentcrew.version`
- `agentcrew.llm.config`
- `agentcrew.llm.prompt`
- `agentcrew.evolve.llmPromptPropose`
- `agentcrew.evolve.loop`
- `agentcrew.evolve.snapshot`

## Manual smoke test

```bash
node openclaw_plugin/install.js
node openclaw_plugin/index.js agentcrew.version
node openclaw_plugin/index.js agentcrew.llm.prompt '{"prompt":"Summarize AgentCrew in one sentence."}'
node openclaw_plugin/index.js agentcrew.evolve.llmPromptPropose '{"promptId":"role.developer","goal":"Improve validation behavior","instructions":"Mention rollback evidence"}'
```

## LLM setup

AgentCrew defaults to the offline `mock` provider. For real providers, set `agentcrew.yaml` and environment variables as documented in `docs/CONFIGURATION.md`.

Example:

```yaml
llm_provider: openai-responses
llm_model: gpt-4.1-mini
llm_api_key_env: OPENAI_API_KEY
```

```bash
export OPENAI_API_KEY="..."
```
