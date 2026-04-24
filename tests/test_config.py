from pathlib import Path

import pytest

from AgentCrew import AgentCrewConfigError
from AgentCrew.config import AgentCrewConfig, find_config_file, load_config


def test_load_config_defaults(monkeypatch):
    monkeypatch.delenv("AGENTCREW_CONFIG", raising=False)
    config = load_config(env={})
    assert config == AgentCrewConfig()


def test_load_yaml_config(tmp_path):
    config_path = tmp_path / "agentcrew.yaml"
    config_path.write_text(
        "team_config: custom/teams.json\nstate_dir: custom-data\nlog_level: DEBUG\n",
        encoding="utf-8",
    )
    config = load_config(config_path, env={})
    assert config.team_config == "custom/teams.json"
    assert config.state_dir == "custom-data"
    assert config.log_level == "DEBUG"


def test_load_json_config(tmp_path):
    config_path = tmp_path / "agentcrew.json"
    config_path.write_text('{"vector_backend": "memory", "call_log_db": "logs/calls.db"}', encoding="utf-8")
    config = load_config(config_path, env={})
    assert config.vector_backend == "memory"
    assert config.call_log_db == "logs/calls.db"


def test_env_overrides_file(tmp_path):
    config_path = tmp_path / "agentcrew.yaml"
    config_path.write_text("log_level: INFO\n", encoding="utf-8")
    config = load_config(config_path, env={"AGENTCREW_LOG_LEVEL": "WARNING"})
    assert config.log_level == "WARNING"


def test_find_config_file(tmp_path):
    config_path = tmp_path / "agentcrew.yml"
    config_path.write_text("state_dir: data\n", encoding="utf-8")
    assert find_config_file(tmp_path) == config_path


def test_rejects_unsupported_config_type(tmp_path):
    config_path = tmp_path / "agentcrew.toml"
    config_path.write_text("state_dir = 'data'\n", encoding="utf-8")
    with pytest.raises(AgentCrewConfigError):
        load_config(config_path, env={})


def test_rejects_non_mapping_config(tmp_path):
    config_path = tmp_path / "agentcrew.yaml"
    config_path.write_text("- not\n- a\n- mapping\n", encoding="utf-8")
    with pytest.raises(AgentCrewConfigError):
        load_config(config_path, env={})
