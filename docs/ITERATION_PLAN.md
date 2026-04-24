# AgentCrew Iteration Plan

This plan tracks the compatibility and supportability work needed to move AgentCrew from an alpha SDK toward a reliable framework.

## P0 - Usability Baseline

- Provide a working CLI entry point for install smoke tests.
- Remove host-specific paths from runtime defaults.
- Keep public imports in `AgentCrew.__init__` importable on clean machines.
- Normalize UTF-8 source files that are imported during normal use.
- Add tests for CLI and path compatibility.

Status: started. The CLI entry point and call log path defaults are implemented.

## P1 - Compatibility Matrix

- Validate Python 3.10, 3.11, 3.12, 3.13, and 3.14 where available.
- Run tests on Windows, Linux, and macOS in CI.
- Replace remaining hard-coded paths with `pathlib.Path`.
- Document environment variables and config precedence.
- Split optional runtime features into extras such as `dev`, `server`, and `memory`.

## P2 - Stability

- Add unit tests for task execution, scheduling, dependency graphs, persistence, and connection pools.
- Add integration tests for team task execution and message flows.
- Introduce a project error hierarchy rooted at `AgentCrewError`.
- Make task state transitions explicit and validate invalid transitions.
- Standardize structured logging and trace identifiers.

## P3 - User Support

- Keep README focused on quick start and link detailed topics under `docs/`.
- Add troubleshooting guidance for install, CLI, encoding, SQLite, and permissions issues.
- Expand examples for dependency workflows, custom agents, persistence, and memory.
- Generate API reference from docstrings as part of release preparation.

## P4 - Extension Surface

- Define stable plugin interfaces for agents, task handlers, tools, memory backends, and LLM providers.
- Add mock and OpenAI-compatible provider abstractions.
- Connect memory modules to task execution flows.
- Consolidate active execution, self-inspection, and self-evolution into narrower documented workflows.
