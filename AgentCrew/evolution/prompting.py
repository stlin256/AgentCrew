"""Prompt assembly helpers backed by versioned evolution assets."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .assets import MemoryPolicyRegistry, PromptRegistry, RoleRegistry


class PromptAssembler:
    """Assemble runtime prompts from versioned prompt, role, and memory assets."""

    def __init__(
        self,
        prompt_registry: PromptRegistry | None = None,
        role_registry: RoleRegistry | None = None,
        memory_policy_registry: MemoryPolicyRegistry | None = None,
        base_dir: str | Path = "data/evolution",
    ):
        base = Path(base_dir)
        self.prompt_registry = prompt_registry or PromptRegistry(base / "prompts.json")
        self.role_registry = role_registry or RoleRegistry(base / "roles.json")
        self.memory_policy_registry = memory_policy_registry or MemoryPolicyRegistry(base / "memory_policies.json")

    def get_prompt(self, prompt_id: str):
        return self.prompt_registry.get(prompt_id)

    def assemble_role_prompt(
        self,
        role_id: str,
        variables: dict[str, Any] | None = None,
        include_system: bool = True,
        memory_policy_id: str = "memory.default",
    ) -> dict[str, Any]:
        """Build a role prompt payload from current versioned assets."""
        variables = variables or {}
        role = self.role_registry.get(role_id)
        if role is None:
            raise KeyError(f"Role not found: {role_id}")

        role_prompt = self.prompt_registry.get(role.prompt_id) if role.prompt_id else None
        system_prompt = self.prompt_registry.get("system.agentcrew") if include_system else None
        memory_policy = self.memory_policy_registry.get(memory_policy_id)

        sections = []
        if system_prompt:
            sections.append(self._render(system_prompt.template, variables))
        sections.append(f"Role: {role.title} ({role.role_id})")
        if role.description:
            sections.append(role.description)
        if role.responsibilities:
            sections.append("Responsibilities:\n" + "\n".join(f"- {item}" for item in role.responsibilities))
        if role.capabilities:
            sections.append("Capabilities:\n" + "\n".join(f"- {item}" for item in role.capabilities))
        if role.constraints:
            sections.append("Constraints:\n" + "\n".join(f"- {item}" for item in role.constraints))
        if role_prompt:
            sections.append(self._render(role_prompt.template, variables))
        if memory_policy:
            sections.append(
                "Memory policy:\n"
                f"- retention_days: {memory_policy.retention_days}\n"
                f"- summarize_after_messages: {memory_policy.summarize_after_messages}\n"
                f"- importance_threshold: {memory_policy.importance_threshold}\n"
                + "\n".join(f"- {rule}" for rule in memory_policy.rules)
            )

        return {
            "role_id": role.role_id,
            "role_version": role.version,
            "prompt_id": role.prompt_id,
            "prompt_version": role_prompt.version if role_prompt else None,
            "system_prompt_version": system_prompt.version if system_prompt else None,
            "memory_policy_id": memory_policy.policy_id if memory_policy else None,
            "memory_policy_version": memory_policy.version if memory_policy else None,
            "content": "\n\n".join(sections),
        }

    def _render(self, template: str, variables: dict[str, Any]) -> str:
        rendered = template
        for key, value in variables.items():
            rendered = rendered.replace("{" + key + "}", str(value))
        return rendered
