#!/usr/bin/env node
"use strict";

const { spawnSync } = require("node:child_process");
const { install, pythonCommand, repoRoot } = require("./install");

function runAgentCrew(args, options = {}) {
  const python = options.python || pythonCommand();
  const result = spawnSync(python, ["-m", "AgentCrew", ...args], {
    cwd: repoRoot(),
    encoding: "utf8",
    stdio: options.capture === false ? "inherit" : "pipe",
    env: { ...process.env, ...(options.env || {}) },
  });
  if (result.error) {
    throw new Error(`Failed to spawn Python for AgentCrew: ${result.error.message}`);
  }
  if (result.status !== 0) {
    throw new Error((result.stdout || result.stderr || "AgentCrew command failed").trim());
  }
  return result.stdout || "";
}

const commands = {
  "agentcrew.install": () => install(),
  "agentcrew.version": () => JSON.parse(runAgentCrew(["version", "--json"])),
  "agentcrew.llm.config": () => JSON.parse(runAgentCrew(["llm", "config", "--json"])),
  "agentcrew.llm.prompt": (input = {}) => {
    if (!input.prompt) throw new Error("agentcrew.llm.prompt requires input.prompt");
    const args = ["llm", "prompt", input.prompt, "--json"];
    if (input.system) args.push("--system", input.system);
    return JSON.parse(runAgentCrew(args));
  },
  "agentcrew.evolve.llmPromptPropose": (input = {}) => {
    if (!input.promptId) throw new Error("agentcrew.evolve.llmPromptPropose requires input.promptId");
    if (!input.goal) throw new Error("agentcrew.evolve.llmPromptPropose requires input.goal");
    const args = ["evolve", "llm-prompt-propose", input.promptId, "--goal", input.goal, "--json"];
    if (input.instructions) args.push("--instructions", input.instructions);
    if (input.rationale) args.push("--rationale", input.rationale);
    if (input.risk) args.push("--risk", input.risk);
    if (input.workspace) args.push("--workspace", input.workspace);
    return JSON.parse(runAgentCrew(args));
  },
  "agentcrew.evolve.loop": (input = {}) => {
    const args = ["evolve", "loop", "--json"];
    if (input.maxFollowups !== undefined) args.push("--max-followups", String(input.maxFollowups));
    if (input.limit !== undefined) args.push("--limit", String(input.limit));
    return JSON.parse(runAgentCrew(args));
  },
  "agentcrew.evolve.snapshot": () => JSON.parse(runAgentCrew(["evolve", "snapshot", "--json"])),
};

function invoke(command, input = {}) {
  const handler = commands[command];
  if (!handler) throw new Error(`Unknown AgentCrew OpenClaw command: ${command}`);
  return handler(input);
}

function manifest() {
  return {
    name: "agentcrew",
    commands: Object.keys(commands),
    repository: "https://github.com/stlin256/AgentCrew.git",
  };
}

if (require.main === module) {
  const command = process.argv[2] || "manifest";
  try {
    const inputArg = process.argv[3];
    const input = inputArg ? JSON.parse(inputArg) : {};
    const result = command === "manifest" ? manifest() : command === "smoke" ? commands["agentcrew.version"]() : invoke(command, input);
    console.log(JSON.stringify(result, null, 2));
  } catch (error) {
    console.error(error && error.stack ? error.stack : String(error));
    process.exit(1);
  }
}

module.exports = { commands, invoke, manifest, runAgentCrew };
