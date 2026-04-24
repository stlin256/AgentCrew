"""Git workspace helpers for safe self-evolution."""
from __future__ import annotations

import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(slots=True)
class GitWorkspaceStatus:
    branch: str
    head: str
    clean: bool
    porcelain: str
    remotes: list[str]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class GitWorkspace:
    """Small wrapper around git commands used by the evolution pipeline."""

    def __init__(self, root: str | Path = "."):
        self.root = Path(root)

    def run_git(self, args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *args],
            cwd=self.root,
            text=True,
            capture_output=True,
            check=check,
        )

    def status(self) -> GitWorkspaceStatus:
        porcelain = self.run_git(["status", "--porcelain"], check=False).stdout.strip()
        branch = self.run_git(["branch", "--show-current"], check=False).stdout.strip()
        head = self.run_git(["rev-parse", "--short", "HEAD"], check=False).stdout.strip()
        remotes_output = self.run_git(["remote"], check=False).stdout.strip()
        return GitWorkspaceStatus(
            branch=branch,
            head=head,
            clean=not porcelain,
            porcelain=porcelain,
            remotes=[line for line in remotes_output.splitlines() if line],
        )

    def require_clean(self, allow_untracked: tuple[str, ...] = (".claude/",)) -> GitWorkspaceStatus:
        status = self.status()
        dirty_lines = []
        for line in status.porcelain.splitlines():
            path = line[3:] if len(line) > 3 else line
            if line.startswith("?? ") and any(path.startswith(prefix) for prefix in allow_untracked):
                continue
            dirty_lines.append(line)
        if dirty_lines:
            raise RuntimeError("Workspace has uncommitted changes:\n" + "\n".join(dirty_lines))
        return status

    def create_branch_name(self, transaction_id: str, prefix: str = "agent/evolve") -> str:
        return f"{prefix}/{transaction_id}"

    def create_worktree_command(self, branch: str, path: str | Path) -> list[str]:
        return ["git", "worktree", "add", "-b", branch, str(path)]

    def fetch_command(self, remote: str = "origin") -> list[str]:
        return ["git", "fetch", remote]
