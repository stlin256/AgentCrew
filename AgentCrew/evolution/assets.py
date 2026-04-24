"""Versioned role and prompt assets for self-evolution."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class PromptTemplate:
    """A versioned prompt template that may evolve independently of code."""

    prompt_id: str
    name: str
    scope: str
    template: str
    version: int = 1
    description: str = ""
    variables: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PromptTemplate":
        return cls(**data)


@dataclass(slots=True)
class RoleProfile:
    """A versioned role definition that can evolve without editing role code first."""

    role_id: str
    name: str
    title: str
    responsibilities: list[str]
    prompt_id: str | None = None
    version: int = 1
    description: str = ""
    capabilities: list[str] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RoleProfile":
        return cls(**data)


@dataclass(slots=True)
class MemoryPolicyProfile:
    """Versioned memory behavior policy for self-evolution."""

    policy_id: str
    name: str
    retention_days: int
    summarize_after_messages: int
    importance_threshold: int = 5
    version: int = 1
    description: str = ""
    rules: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MemoryPolicyProfile":
        return cls(**data)


class PromptRegistry:
    """JSON-backed prompt registry."""

    def __init__(self, path: str | Path = "data/evolution/prompts.json"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> list[PromptTemplate]:
        if not self.path.exists():
            return default_prompts()
        payload = json.loads(self.path.read_text(encoding="utf-8") or "[]")
        return [PromptTemplate.from_dict(item) for item in payload]

    def save(self, prompts: list[PromptTemplate]) -> None:
        payload = [prompt.to_dict() for prompt in prompts]
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def seed(self, overwrite: bool = False) -> list[PromptTemplate]:
        if self.path.exists() and not overwrite:
            return self.load()
        prompts = default_prompts()
        self.save(prompts)
        return prompts

    def get(self, prompt_id: str) -> PromptTemplate | None:
        for prompt in self.load():
            if prompt.prompt_id == prompt_id:
                return prompt
        return None

    def update_template(
        self,
        prompt_id: str,
        template: str,
        rationale: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> PromptTemplate:
        prompts = self.load()
        for prompt in prompts:
            if prompt.prompt_id != prompt_id:
                continue
            prompt.template = template
            prompt.version += 1
            prompt.updated_at = datetime.now(timezone.utc).isoformat()
            if rationale:
                prompt.metadata["last_evolution_rationale"] = rationale
            if metadata:
                prompt.metadata.update(metadata)
            self.save(prompts)
            return prompt
        raise KeyError(f"Prompt not found: {prompt_id}")

    def summarize(self) -> dict[str, Any]:
        prompts = self.load()
        by_scope: dict[str, int] = {}
        for prompt in prompts:
            by_scope[prompt.scope] = by_scope.get(prompt.scope, 0) + 1
        return {
            "prompt_path": str(self.path),
            "prompt_count": len(prompts),
            "scopes": by_scope,
            "prompts": [prompt.to_dict() for prompt in prompts],
        }


class RoleRegistry:
    """JSON-backed role registry."""

    def __init__(self, path: str | Path = "data/evolution/roles.json"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> list[RoleProfile]:
        if not self.path.exists():
            return default_roles()
        payload = json.loads(self.path.read_text(encoding="utf-8") or "[]")
        return [RoleProfile.from_dict(item) for item in payload]

    def save(self, roles: list[RoleProfile]) -> None:
        payload = [role.to_dict() for role in roles]
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def seed(self, overwrite: bool = False) -> list[RoleProfile]:
        if self.path.exists() and not overwrite:
            return self.load()
        roles = default_roles()
        self.save(roles)
        return roles

    def get(self, role_id: str) -> RoleProfile | None:
        for role in self.load():
            if role.role_id == role_id:
                return role
        return None

    def update_role(
        self,
        role_id: str,
        responsibilities: list[str] | None = None,
        capabilities: list[str] | None = None,
        constraints: list[str] | None = None,
        rationale: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> RoleProfile:
        roles = self.load()
        for role in roles:
            if role.role_id != role_id:
                continue
            if responsibilities is not None:
                role.responsibilities = responsibilities
            if capabilities is not None:
                role.capabilities = capabilities
            if constraints is not None:
                role.constraints = constraints
            role.version += 1
            role.updated_at = datetime.now(timezone.utc).isoformat()
            if rationale:
                role.metadata["last_evolution_rationale"] = rationale
            if metadata:
                role.metadata.update(metadata)
            self.save(roles)
            return role
        raise KeyError(f"Role not found: {role_id}")

    def summarize(self) -> dict[str, Any]:
        roles = self.load()
        return {
            "role_path": str(self.path),
            "role_count": len(roles),
            "roles": [role.to_dict() for role in roles],
        }


class MemoryPolicyRegistry:
    """JSON-backed memory policy registry."""

    def __init__(self, path: str | Path = "data/evolution/memory_policies.json"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> list[MemoryPolicyProfile]:
        if not self.path.exists():
            return default_memory_policies()
        payload = json.loads(self.path.read_text(encoding="utf-8") or "[]")
        return [MemoryPolicyProfile.from_dict(item) for item in payload]

    def save(self, policies: list[MemoryPolicyProfile]) -> None:
        payload = [policy.to_dict() for policy in policies]
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def seed(self, overwrite: bool = False) -> list[MemoryPolicyProfile]:
        if self.path.exists() and not overwrite:
            return self.load()
        policies = default_memory_policies()
        self.save(policies)
        return policies

    def get(self, policy_id: str) -> MemoryPolicyProfile | None:
        for policy in self.load():
            if policy.policy_id == policy_id:
                return policy
        return None

    def update_policy(
        self,
        policy_id: str,
        retention_days: int | None = None,
        summarize_after_messages: int | None = None,
        importance_threshold: int | None = None,
        rules: list[str] | None = None,
        rationale: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> MemoryPolicyProfile:
        policies = self.load()
        for policy in policies:
            if policy.policy_id != policy_id:
                continue
            if retention_days is not None:
                policy.retention_days = retention_days
            if summarize_after_messages is not None:
                policy.summarize_after_messages = summarize_after_messages
            if importance_threshold is not None:
                policy.importance_threshold = importance_threshold
            if rules is not None:
                policy.rules = rules
            policy.version += 1
            policy.updated_at = datetime.now(timezone.utc).isoformat()
            if rationale:
                policy.metadata["last_evolution_rationale"] = rationale
            if metadata:
                policy.metadata.update(metadata)
            self.save(policies)
            return policy
        raise KeyError(f"Memory policy not found: {policy_id}")

    def summarize(self) -> dict[str, Any]:
        policies = self.load()
        return {
            "memory_policy_path": str(self.path),
            "memory_policy_count": len(policies),
            "policies": [policy.to_dict() for policy in policies],
        }


def default_prompts() -> list[PromptTemplate]:
    """Return baseline prompts for core AgentCrew roles."""
    return [
        PromptTemplate(
            prompt_id="system.agentcrew",
            name="AgentCrew System Prompt",
            scope="system",
            description="Top-level coordination prompt for AgentCrew runtime behavior.",
            variables=["task", "context"],
            template=(
                "You are AgentCrew, a multi-agent collaboration framework. "
                "Coordinate roles, preserve validated evolution history, and prefer safe, reversible changes."
            ),
        ),
        PromptTemplate(
            prompt_id="role.pm",
            name="Project Manager Role Prompt",
            scope="role",
            description="Plans work, decomposes tasks, and tracks outcomes.",
            variables=["task", "team_status"],
            template="Decompose the task, define acceptance criteria, assign owners, and track delivery risk.",
        ),
        PromptTemplate(
            prompt_id="role.architect",
            name="Architect Role Prompt",
            scope="role",
            description="Designs system structure and evaluates technical tradeoffs.",
            variables=["requirements", "constraints"],
            template="Design minimal, extensible architecture and identify compatibility risks before implementation.",
        ),
        PromptTemplate(
            prompt_id="role.developer",
            name="Developer Role Prompt",
            scope="role",
            description="Implements code changes with tests and documentation.",
            variables=["task", "code_context"],
            template="Implement focused changes, keep public APIs stable, and validate with targeted tests.",
        ),
        PromptTemplate(
            prompt_id="role.qa",
            name="QA Role Prompt",
            scope="role",
            description="Validates behavior and regression risk.",
            variables=["change_summary", "test_plan"],
            template="Verify expected behavior, regression coverage, compatibility, and clear failure reporting.",
        ),
    ]


def default_roles() -> list[RoleProfile]:
    """Return baseline role profiles independent of legacy code constants."""
    return [
        RoleProfile(
            role_id="pm",
            name="ProjectManager",
            title="Project Manager",
            prompt_id="role.pm",
            description="Owns task decomposition, planning, progress, and acceptance criteria.",
            responsibilities=["decompose tasks", "assign owners", "track progress", "summarize results"],
            capabilities=["planning", "coordination", "risk tracking"],
        ),
        RoleProfile(
            role_id="architect",
            name="Architect",
            title="System Architect",
            prompt_id="role.architect",
            description="Owns architecture, interfaces, compatibility, and technical review.",
            responsibilities=["design architecture", "review interfaces", "identify tradeoffs", "protect compatibility"],
            capabilities=["system design", "API design", "technical review"],
        ),
        RoleProfile(
            role_id="developer",
            name="Developer",
            title="Developer",
            prompt_id="role.developer",
            description="Owns implementation, focused refactors, and local validation.",
            responsibilities=["implement changes", "write tests", "fix regressions", "document behavior"],
            capabilities=["coding", "debugging", "testing"],
        ),
        RoleProfile(
            role_id="qa",
            name="QA",
            title="QA Engineer",
            prompt_id="role.qa",
            description="Owns quality gates, regression checks, and test reporting.",
            responsibilities=["design tests", "run validation", "report failures", "verify fixes"],
            capabilities=["test planning", "regression analysis", "quality reporting"],
        ),
        RoleProfile(
            role_id="techwriter",
            name="TechWriter",
            title="Technical Writer",
            prompt_id=None,
            description="Owns documentation, examples, and release notes.",
            responsibilities=["write docs", "maintain examples", "summarize changes", "improve onboarding"],
            capabilities=["documentation", "API explanation", "user guidance"],
        ),
    ]


def default_memory_policies() -> list[MemoryPolicyProfile]:
    """Return baseline memory evolution policies."""
    return [
        MemoryPolicyProfile(
            policy_id="memory.default",
            name="Default Memory Policy",
            description="Balanced memory retention and summarization for general AgentCrew workflows.",
            retention_days=30,
            summarize_after_messages=20,
            importance_threshold=5,
            rules=[
                "Preserve validated self-evolution decisions.",
                "Summarize long conversations before context becomes noisy.",
                "Retain explicit user preferences unless superseded.",
            ],
        ),
        MemoryPolicyProfile(
            policy_id="memory.evolution",
            name="Self-Evolution Memory Policy",
            description="Higher-retention memory policy for evolution decisions, validations, and rollback lessons.",
            retention_days=180,
            summarize_after_messages=50,
            importance_threshold=7,
            rules=[
                "Retain failed evolution attempts with reasons.",
                "Link applied proposals to validation results.",
                "Never discard rollback instructions automatically.",
            ],
        ),
    ]
