"""Domain model for AgentCrew self-evolution targets and proposals."""
from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class EvolutionDomain(str, Enum):
    """Supported areas that AgentCrew can evolve over time."""

    ROLES = "roles"
    PROMPTS = "prompts"
    MEMORY = "memory"
    ARCHITECTURE = "architecture"
    CODE = "code"


class ProposalStatus(str, Enum):
    """Lifecycle status for an evolution proposal."""

    PROPOSED = "proposed"
    APPROVED = "approved"
    APPLIED = "applied"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass(slots=True)
class EvolutionTarget:
    """A concrete system element that may evolve."""

    domain: EvolutionDomain
    name: str
    path: str | None = None
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["domain"] = self.domain.value
        return payload


@dataclass(slots=True)
class EvolutionProposal:
    """A proposed change to a target, before mutation happens."""

    target: EvolutionTarget
    goal: str
    rationale: str
    change_type: str = "improve"
    risk: str = "medium"
    status: ProposalStatus = ProposalStatus.PROPOSED
    proposal_id: str = field(default_factory=lambda: f"proposal-{uuid.uuid4().hex[:12]}")
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["target"] = self.target.to_dict()
        payload["status"] = self.status.value
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EvolutionProposal":
        target_data = data["target"]
        target = EvolutionTarget(
            domain=EvolutionDomain(target_data["domain"]),
            name=target_data["name"],
            path=target_data.get("path"),
            description=target_data.get("description", ""),
            metadata=target_data.get("metadata", {}),
        )
        return cls(
            target=target,
            goal=data["goal"],
            rationale=data["rationale"],
            change_type=data.get("change_type", "improve"),
            risk=data.get("risk", "medium"),
            status=ProposalStatus(data.get("status", ProposalStatus.PROPOSED.value)),
            proposal_id=data.get("proposal_id", f"proposal-{uuid.uuid4().hex[:12]}"),
            created_at=data.get("created_at", datetime.now(timezone.utc).isoformat()),
            metadata=data.get("metadata", {}),
        )


@dataclass(slots=True)
class EvolutionPolicy:
    """Safety policy for each evolution domain."""

    domain: EvolutionDomain
    auto_apply: bool = False
    requires_validation: bool = True
    requires_review: bool = True
    protected_paths: list[str] = field(default_factory=list)
    max_risk: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["domain"] = self.domain.value
        return payload


def default_policies() -> dict[EvolutionDomain, EvolutionPolicy]:
    """Return conservative defaults for all supported domains."""
    return {
        EvolutionDomain.ROLES: EvolutionPolicy(
            EvolutionDomain.ROLES,
            auto_apply=False,
            requires_review=True,
            protected_paths=["AgentCrew/agents/"],
        ),
        EvolutionDomain.PROMPTS: EvolutionPolicy(
            EvolutionDomain.PROMPTS,
            auto_apply=False,
            requires_review=True,
            protected_paths=["prompts/", "AgentCrew/prompts/"],
        ),
        EvolutionDomain.MEMORY: EvolutionPolicy(
            EvolutionDomain.MEMORY,
            auto_apply=False,
            requires_review=True,
            protected_paths=["data/memory/", "AgentCrew/memory/"],
        ),
        EvolutionDomain.ARCHITECTURE: EvolutionPolicy(
            EvolutionDomain.ARCHITECTURE,
            auto_apply=False,
            requires_review=True,
            protected_paths=["AgentCrew/", "pyproject.toml"],
            max_risk="high",
        ),
        EvolutionDomain.CODE: EvolutionPolicy(
            EvolutionDomain.CODE,
            auto_apply=False,
            requires_review=True,
            protected_paths=["AgentCrew/", "tests/"],
            max_risk="medium",
        ),
    }


class ProposalStore:
    """JSON-backed proposal store used before changes become patches."""

    def __init__(self, path: str | Path = "data/evolution/proposals.json"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> list[EvolutionProposal]:
        if not self.path.exists():
            return []
        data = json.loads(self.path.read_text(encoding="utf-8") or "[]")
        return [EvolutionProposal.from_dict(item) for item in data]

    def save(self, proposals: list[EvolutionProposal]) -> None:
        payload = [proposal.to_dict() for proposal in proposals]
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def add(self, proposal: EvolutionProposal) -> EvolutionProposal:
        proposals = self.load()
        proposals.append(proposal)
        self.save(proposals)
        return proposal

    def get(self, proposal_id: str) -> EvolutionProposal | None:
        for proposal in self.load():
            if proposal.proposal_id == proposal_id:
                return proposal
        return None

    def update_status(
        self,
        proposal_id: str,
        status: ProposalStatus,
        metadata: dict[str, Any] | None = None,
    ) -> EvolutionProposal:
        proposals = self.load()
        for proposal in proposals:
            if proposal.proposal_id != proposal_id:
                continue
            proposal.status = status
            if metadata:
                proposal.metadata.update(metadata)
            proposal.metadata["status_updated_at"] = datetime.now(timezone.utc).isoformat()
            self.save(proposals)
            return proposal
        raise KeyError(f"Proposal not found: {proposal_id}")

    def summarize(self) -> dict[str, Any]:
        proposals = self.load()
        by_domain: dict[str, int] = {}
        by_status: dict[str, int] = {}
        for proposal in proposals:
            by_domain[proposal.target.domain.value] = by_domain.get(proposal.target.domain.value, 0) + 1
            by_status[proposal.status.value] = by_status.get(proposal.status.value, 0) + 1
        return {
            "proposal_path": str(self.path),
            "proposal_count": len(proposals),
            "domains": by_domain,
            "statuses": by_status,
            "proposals": [proposal.to_dict() for proposal in proposals],
        }


def built_in_targets() -> list[EvolutionTarget]:
    """Return the initial set of known self-evolution targets."""
    return [
        EvolutionTarget(
            domain=EvolutionDomain.ROLES,
            name="default_agent_roles",
            path="AgentCrew/agents/__init__.py",
            description="Built-in role definitions and team composition.",
        ),
        EvolutionTarget(
            domain=EvolutionDomain.PROMPTS,
            name="system_prompt_templates",
            path="prompts/",
            description="System and role prompt templates when a prompt registry is added.",
        ),
        EvolutionTarget(
            domain=EvolutionDomain.MEMORY,
            name="memory_subsystem",
            path="AgentCrew/memory/",
            description="Short-term, long-term, context, and vector memory behavior.",
        ),
        EvolutionTarget(
            domain=EvolutionDomain.ARCHITECTURE,
            name="framework_architecture",
            path="AgentCrew/",
            description="Module boundaries, public APIs, orchestration, and plugin surfaces.",
        ),
        EvolutionTarget(
            domain=EvolutionDomain.CODE,
            name="source_code",
            path="AgentCrew/",
            description="Implementation code and tests.",
        ),
    ]
