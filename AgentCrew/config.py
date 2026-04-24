"""Configuration loading helpers for AgentCrew."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any, Mapping

try:
    import yaml
except ImportError:  # pragma: no cover - exercised when optional dependency is absent.
    yaml = None

from .errors import AgentCrewConfigError

ENV_PREFIX = "AGENTCREW_"
DEFAULT_CONFIG_FILENAMES = ("agentcrew.yaml", "agentcrew.yml", "agentcrew.json")


@dataclass(slots=True)
class AgentCrewConfig:
    """Runtime configuration for common AgentCrew entry points."""

    team_config: str = "data/agent_teams.json"
    state_dir: str = "data"
    call_log_db: str | None = None
    log_level: str = "INFO"
    vector_backend: str = "memory"
    llm_provider: str = "mock"
    llm_model: str = "mock"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key_env: str = "OPENAI_API_KEY"
    llm_temperature: float = 0.2
    llm_timeout: int = 60

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def find_config_file(start_dir: str | Path = ".") -> Path | None:
    """Find the first supported AgentCrew config file in a directory."""
    base = Path(start_dir)
    for filename in DEFAULT_CONFIG_FILENAMES:
        candidate = base / filename
        if candidate.exists():
            return candidate
    return None


def load_config(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> AgentCrewConfig:
    """Load configuration from defaults, an optional file, and environment variables.

    Precedence is: defaults < config file < environment variables.
    If `path` is omitted, `AGENTCREW_CONFIG` is honored first, then the current
    directory is searched for `agentcrew.yaml`, `agentcrew.yml`, or `agentcrew.json`.
    """
    env = env or os.environ
    config_data: dict[str, Any] = {}

    resolved_path = _resolve_config_path(path, env)
    if resolved_path:
        config_data.update(_read_config_file(resolved_path))

    config_data.update(_read_env_overrides(env))
    valid_keys = {field.name for field in fields(AgentCrewConfig)}
    filtered = {key: value for key, value in config_data.items() if key in valid_keys}
    return AgentCrewConfig(**filtered)


def _resolve_config_path(path: str | Path | None, env: Mapping[str, str]) -> Path | None:
    if path:
        return Path(path).expanduser()

    env_path = env.get(f"{ENV_PREFIX}CONFIG")
    if env_path:
        return Path(env_path).expanduser()

    return find_config_file()


def _read_config_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise AgentCrewConfigError(f"AgentCrew config file not found: {path}")

    suffix = path.suffix.lower()
    text = path.read_text(encoding="utf-8")
    if suffix == ".json":
        data = json.loads(text) if text.strip() else {}
    elif suffix in {".yaml", ".yml"}:
        if yaml is None:
            raise AgentCrewConfigError("PyYAML is required to load YAML config files.")
        data = yaml.safe_load(text) or {}
    else:
        raise AgentCrewConfigError(f"Unsupported AgentCrew config file type: {path.suffix}")

    if not isinstance(data, dict):
        raise AgentCrewConfigError("AgentCrew config must be a mapping/object.")
    return data


def _read_env_overrides(env: Mapping[str, str]) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for field in fields(AgentCrewConfig):
        env_name = f"{ENV_PREFIX}{field.name.upper()}"
        if env_name in env:
            overrides[field.name] = _coerce_env_value(env[env_name], field.name)
    return overrides


def _coerce_env_value(value: str, field_name: str) -> Any:
    int_fields = {"llm_timeout"}
    float_fields = {"llm_temperature"}
    if field_name in int_fields:
        return int(value)
    if field_name in float_fields:
        return float(value)
    return value
