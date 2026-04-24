#!/usr/bin/env node
"use strict";

const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

function repoRoot() {
  return path.resolve(__dirname, "..");
}

function pythonCommand() {
  const configured = process.env.AGENTCREW_PYTHON;
  if (configured) return configured;
  const candidates = process.platform === "win32" ? ["python", "py"] : ["python3", "python"];
  for (const candidate of candidates) {
    const result = spawnSync(candidate, ["--version"], { encoding: "utf8" });
    if (result.status === 0) return candidate;
  }
  throw new Error("Python 3.10+ was not found. Set AGENTCREW_PYTHON to a Python executable.");
}

function run(command, args, options = {}) {
  const result = spawnSync(command, args, {
    cwd: options.cwd || repoRoot(),
    stdio: options.capture ? "pipe" : "inherit",
    encoding: "utf8",
    shell: false,
    env: { ...process.env, ...(options.env || {}) },
  });
  if (result.status !== 0) {
    const detail = result.stderr || result.stdout || `${command} ${args.join(" ")} failed`;
    throw new Error(detail.trim());
  }
  return result.stdout || "";
}

function ensureRepositoryShape(root) {
  for (const required of ["pyproject.toml", "AgentCrew", "openclaw.plugin.json"]) {
    if (!fs.existsSync(path.join(root, required))) {
      throw new Error(`AgentCrew repository is incomplete: missing ${required}`);
    }
  }
}

function install(options = {}) {
  const root = repoRoot();
  ensureRepositoryShape(root);
  const python = pythonCommand();
  const pipArgs = ["-m", "pip", "install"];
  if (options.upgrade || process.env.AGENTCREW_OPENCLAW_UPGRADE === "1") {
    pipArgs.push("--upgrade");
  }
  pipArgs.push("-e", root);
  run(python, pipArgs);
  run(python, ["-m", "AgentCrew", "version", "--json"], { capture: true });
  run(python, ["-m", "AgentCrew", "llm", "config", "--json"], { capture: true });
  run(python, ["-m", "AgentCrew", "evolve", "assets", "--seed", "--json"], { capture: true });
  return {
    ok: true,
    python,
    repository: root,
    commands: {
      cli: `${python} -m AgentCrew`,
      llmConfig: `${python} -m AgentCrew llm config`,
      evolveLoop: `${python} -m AgentCrew evolve loop --max-followups 2`,
    },
  };
}

if (require.main === module) {
  try {
    const result = install({ upgrade: process.argv.includes("--upgrade") });
    console.log(JSON.stringify(result, null, 2));
  } catch (error) {
    console.error(error && error.stack ? error.stack : String(error));
    process.exit(1);
  }
}

module.exports = { install, pythonCommand, repoRoot, run };
