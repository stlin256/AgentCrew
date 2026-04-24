"""Tests for the AgentCrew command line interface."""
import json

from AgentCrew.cli import main
from AgentCrew.call_logger import get_default_call_log_db


def test_cli_version_json(capsys):
    assert main(["version", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["version"]


def test_cli_lists_default_teams(capsys):
    assert main(["teams", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert "AgentCrew_dev" in payload


def test_cli_creates_task(capsys):
    assert main([
        "task",
        "create",
        "CLI Task",
        "--description",
        "created by test",
        "--assignee",
        "Developer-A",
        "--json",
    ]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["title"] == "CLI Task"
    assert payload["assignee"] == "Developer-A"
    assert payload["metadata"]["task_type"] == "default"


def test_cli_rejects_missing_task(capsys):
    assert main(["task", "show", "missing-task"]) == 1
    assert "Task not found" in capsys.readouterr().out


def test_default_call_log_path_is_platform_safe(monkeypatch):
    custom_db = "C:/agentcrew-test/calls.db"
    monkeypatch.setenv("AGENTCREW_CALL_LOG_DB", custom_db)
    assert str(get_default_call_log_db()).replace("\\", "/") == custom_db
