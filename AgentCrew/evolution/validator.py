"""Validation gates for self-evolution changes."""
from __future__ import annotations

import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class ValidationResult:
    """Result of one validation command."""

    name: str
    command: list[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.returncode == 0

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["passed"] = self.passed
        return payload


class ValidationGate:
    """Run deterministic checks before evolution changes can be accepted."""

    def __init__(self, workspace: str | Path = "."):
        self.workspace = Path(workspace)

    def default_checks(self) -> list[tuple[str, list[str]]]:
        return [
            ("compile", ["python", "-m", "compileall", "-q", "AgentCrew"]),
            ("tests", ["python", "-m", "pytest", "--basetemp", ".pytest-tmp"]),
            ("import", ["python", "-c", "import AgentCrew; print(AgentCrew.__version__)"]),
            ("cli", ["python", "-m", "AgentCrew.cli", "version", "--json"]),
        ]

    def run(self, checks: list[tuple[str, list[str]]] | None = None, timeout: int = 120) -> list[ValidationResult]:
        results = []
        for name, command in checks or self.default_checks():
            completed = subprocess.run(
                command,
                cwd=self.workspace,
                text=True,
                capture_output=True,
                timeout=timeout,
            )
            results.append(
                ValidationResult(
                    name=name,
                    command=command,
                    returncode=completed.returncode,
                    stdout=completed.stdout,
                    stderr=completed.stderr,
                )
            )
        return results

    def run_summary(self, checks: list[tuple[str, list[str]]] | None = None) -> dict[str, Any]:
        results = self.run(checks=checks)
        return {
            "passed": all(result.passed for result in results),
            "results": [result.to_dict() for result in results],
        }
