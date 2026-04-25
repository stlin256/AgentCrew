"""Tests for OpenClaw plugin installation metadata."""
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_openclaw_root_manifest_points_to_plugin_entry():
    manifest = json.loads((ROOT / "openclaw.plugin.json").read_text(encoding="utf-8-sig"))

    assert manifest["name"] == "agentcrew"
    assert manifest["repository"] == "https://github.com/stlin256/AgentCrew.git"
    assert manifest["entry"] == "openclaw_plugin/index.js"
    assert manifest["install"]["command"] == "node"
    assert "openclaw_plugin/install.js" in manifest["install"]["args"]
    command_names = {command["name"] for command in manifest["commands"]}
    assert "agentcrew.llm.prompt" in command_names
    assert "agentcrew.evolve.llmPromptPropose" in command_names


def test_openclaw_plugin_package_and_scripts_exist():
    package = json.loads((ROOT / "openclaw_plugin" / "package.json").read_text(encoding="utf-8-sig"))

    assert package["main"] == "index.js"
    assert package["scripts"]["install:agentcrew"] == "node install.js"
    assert (ROOT / "openclaw_plugin" / "install.js").exists()
    assert (ROOT / "openclaw_plugin" / "index.js").exists()
