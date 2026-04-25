"""Self-evolution pipeline orchestration."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .git_ops import GitWorkspace
from .ledger import EvolutionLedger
from .recommendations import EvolutionRecommender
from .reporting import EvolutionReportStore
from .scoring import EvolutionScorer
from .validator import ValidationGate
from .assets import MemoryPolicyRegistry, PromptRegistry, RoleRegistry
from .domains import (
    EvolutionDomain,
    EvolutionProposal,
    ProposalStatus,
    ProposalStore,
    built_in_targets,
    default_policies,
)


class EvolutionPipeline:
    """Coordinate inspect-plan-validate phases with an auditable ledger."""

    def __init__(
        self,
        workspace: str | Path = ".",
        ledger: EvolutionLedger | None = None,
        validator: ValidationGate | None = None,
        git_workspace: GitWorkspace | None = None,
        proposal_store: ProposalStore | None = None,
        prompt_registry: PromptRegistry | None = None,
        role_registry: RoleRegistry | None = None,
        memory_policy_registry: MemoryPolicyRegistry | None = None,
        report_store: EvolutionReportStore | None = None,
        llm_provider: Any | None = None,
    ):
        self.workspace = Path(workspace)
        self.ledger = ledger or EvolutionLedger(self.workspace / "data" / "evolution" / "ledger.jsonl")
        self.validator = validator or ValidationGate(self.workspace)
        self.git = git_workspace or GitWorkspace(self.workspace)
        self.proposal_store = proposal_store or ProposalStore(self.workspace / "data" / "evolution" / "proposals.json")
        self.prompt_registry = prompt_registry or PromptRegistry(self.workspace / "data" / "evolution" / "prompts.json")
        self.role_registry = role_registry or RoleRegistry(self.workspace / "data" / "evolution" / "roles.json")
        self.memory_policy_registry = memory_policy_registry or MemoryPolicyRegistry(self.workspace / "data" / "evolution" / "memory_policies.json")
        self.report_store = report_store or EvolutionReportStore(self.workspace / "data" / "evolution" / "reports.jsonl")
        self.llm_provider = llm_provider

    def _get_llm_provider(self):
        if self.llm_provider is not None:
            return self.llm_provider
        from AgentCrew.llm import create_llm_provider

        self.llm_provider = create_llm_provider()
        return self.llm_provider

    def recommend_next_actions(self, limit: int = 20) -> dict[str, Any]:
        """Recommend next actions from scored evolution reports."""
        return EvolutionRecommender(EvolutionScorer(self.report_store)).recommend(limit=limit)

    def run_autonomous_loop(
        self,
        limit: int = 20,
        validate: bool = True,
        max_followups: int | None = None,
    ) -> dict[str, Any]:
        """Run one safe observe-score-recommend-propose loop without applying mutations."""
        transaction_id = self.ledger.new_transaction_id("loop")
        validation = self.validator.run_summary() if validate else {"skipped": True, "passed": True, "results": []}
        status = "passed" if validation.get("passed") else "blocked"
        self.ledger.append(
            transaction_id,
            "loop-validate",
            status,
            "Validated workspace before autonomous evolution loop",
            validation,
        )

        scores = self.score_reports(limit=limit)
        recommendations = self.recommend_next_actions(limit=limit)
        followup = self.create_followup_proposals(limit=limit, max_proposals=max_followups) if validation.get("passed") else {
            "transaction_id": None,
            "proposal_count": 0,
            "skipped_count": 0,
            "skipped": [],
            "blocked_reason": "validation_failed",
        }
        payload = {
            "limit": limit,
            "validation": validation,
            "scores": scores,
            "recommendations": recommendations,
            "followup": followup,
        }
        payload["summary"] = self._loop_summary(payload)
        self.ledger.append(
            transaction_id,
            "loop-finish",
            status,
            "Completed autonomous evolution loop iteration",
            payload,
        )
        report = self.report_store.append(
            transaction_id,
            "evolution_loop",
            status,
            payload["summary"],
            payload,
        )
        return {"transaction_id": transaction_id, "report": report.to_dict(), **payload}

    def _loop_summary(self, payload: dict[str, Any]) -> str:
        validation_status = "passed" if payload["validation"].get("passed") else "blocked"
        report_count = payload["scores"].get("report_count", 0)
        next_action = payload["recommendations"].get("next_action", "observe")
        proposal_count = payload["followup"].get("proposal_count", 0)
        skipped_count = payload["followup"].get("skipped_count", 0)
        return (
            f"Loop validation {validation_status}; scored {report_count} apply reports; "
            f"next action {next_action}; created {proposal_count} follow-up proposals; "
            f"skipped {skipped_count}."
        )

    def create_followup_proposals(self, limit: int = 20, max_proposals: int | None = None) -> dict[str, Any]:
        """Turn non-keep recommendations into auditable follow-up proposals."""
        transaction_id = self.ledger.new_transaction_id("followup")
        recommendations = self.recommend_next_actions(limit=limit)
        targets = {target.domain: target for target in built_in_targets()}
        existing_sources = self._existing_followup_sources()
        proposals: list[EvolutionProposal] = []
        skipped: list[dict[str, Any]] = []

        for recommendation in recommendations["recommendations"]:
            if recommendation["action"] == "keep":
                continue
            source_key = self._followup_source_key(recommendation)
            if source_key in existing_sources:
                skipped.append({"source": source_key, "reason": "follow-up proposal already exists"})
                continue
            if max_proposals is not None and len(proposals) >= max_proposals:
                skipped.append({"source": source_key, "reason": "follow-up proposal budget exhausted"})
                continue
            target = targets[self._followup_domain(recommendation)]
            proposal = EvolutionProposal(
                target=target,
                goal=self._followup_goal(recommendation),
                rationale=self._followup_rationale(recommendation),
                change_type="rework" if recommendation["action"] == "rollback_or_rework" else "improve",
                risk="high" if recommendation["priority"] == "high" else "medium",
                metadata={
                    "operation": "followup_plan",
                    "source_report_id": recommendation.get("report_id"),
                    "source_transaction_id": recommendation.get("transaction_id"),
                    "source_proposal_id": recommendation.get("metadata", {}).get("proposal_id"),
                    "recommendation": recommendation,
                    "auto_apply_allowed": False,
                },
            )
            self.proposal_store.add(proposal)
            proposals.append(proposal)
            existing_sources.add(source_key)

        payload = {
            "limit": limit,
            "max_proposals": max_proposals,
            "next_action": recommendations["next_action"],
            "proposal_count": len(proposals),
            "proposals": [proposal.to_dict() for proposal in proposals],
            "skipped_count": len(skipped),
            "skipped": skipped,
            "recommendations": recommendations["recommendations"],
        }
        self.ledger.append(
            transaction_id,
            "followup-plan",
            "proposed" if proposals else "skipped",
            "Created follow-up proposals from evolution recommendations",
            payload,
        )
        return {"transaction_id": transaction_id, **payload}

    def score_reports(self, limit: int = 20) -> dict[str, Any]:
        """Score recent evolution reports and recommend next actions."""
        return EvolutionScorer(self.report_store).score_recent(limit=limit)

    def _followup_domain(self, recommendation: dict[str, Any]) -> EvolutionDomain:
        if recommendation["action"] == "rollback_or_rework":
            return EvolutionDomain.CODE
        return EvolutionDomain.ARCHITECTURE

    def _followup_goal(self, recommendation: dict[str, Any]) -> str:
        report_id = recommendation.get("report_id") or "unknown report"
        if recommendation["action"] == "rollback_or_rework":
            return f"Rework failed evolution from {report_id} before any further application"
        return f"Plan a follow-up iteration for evolution report {report_id}"

    def _followup_rationale(self, recommendation: dict[str, Any]) -> str:
        reasons = recommendation.get("metadata", {}).get("reasons", [])
        reason_text = "; ".join(reasons) if reasons else recommendation["reason"]
        return f"{recommendation['reason']} Evidence: {reason_text}"

    def _followup_source_key(self, recommendation: dict[str, Any]) -> str:
        return recommendation.get("report_id") or recommendation.get("transaction_id") or "unknown"

    def _existing_followup_sources(self) -> set[str]:
        sources: set[str] = set()
        for proposal in self.proposal_store.load():
            if proposal.metadata.get("operation") != "followup_plan":
                continue
            source = proposal.metadata.get("source_report_id") or proposal.metadata.get("source_transaction_id")
            if source:
                sources.add(source)
        return sources

    def status(self, limit: int = 20) -> dict[str, Any]:
        git_status = self.git.status().to_dict()
        ledger_summary = self.ledger.summarize(limit=limit)
        return {
            "workspace": str(self.workspace),
            "git": git_status,
            "ledger": ledger_summary,
            "proposals": self.proposal_store.summarize(),
            "targets": [target.to_dict() for target in built_in_targets()],
            "policies": {domain.value: policy.to_dict() for domain, policy in default_policies().items()},
            "assets": self.assets_summary(),
            "reports": self.report_store.summarize(),
        }

    def evolution_snapshot(self) -> dict[str, Any]:
        """Create a deterministic snapshot of local self-evolution state."""
        transaction_id = self.ledger.new_transaction_id("snapshot")
        protected_paths = self.protected_evolution_paths()
        path_states = [self._snapshot_path_state(path) for path in protected_paths]
        fingerprint_source = "\n".join(
            f"{item['path']}:{item['exists']}:{item['sha256']}" for item in path_states
        )
        fingerprint = hashlib.sha256(fingerprint_source.encode("utf-8")).hexdigest()
        payload = {
            "fingerprint": fingerprint,
            "protected_paths": protected_paths,
            "path_states": path_states,
            "assets": self.assets_summary(),
            "proposals": self.proposal_store.summarize(),
            "reports": self.report_store.summarize(),
        }
        self.ledger.append(
            transaction_id,
            "snapshot",
            "recorded",
            "Recorded local self-evolution state snapshot",
            payload,
        )
        return {"transaction_id": transaction_id, **payload}

    def _snapshot_path_state(self, display_path: str) -> dict[str, Any]:
        path = self.workspace / display_path
        if path.is_file():
            return {
                "path": display_path,
                "exists": True,
                "kind": "file",
                "sha256": self._file_sha256(path),
            }
        if path.is_dir():
            digest = hashlib.sha256()
            file_count = 0
            for child in sorted(item for item in path.rglob("*") if item.is_file()):
                file_count += 1
                digest.update(self._display_path(child).encode("utf-8"))
                digest.update(self._file_sha256(child).encode("utf-8"))
            return {
                "path": display_path,
                "exists": True,
                "kind": "directory",
                "sha256": digest.hexdigest(),
                "file_count": file_count,
            }
        return {"path": display_path, "exists": False, "kind": "missing", "sha256": None}

    def _file_sha256(self, path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def run_validation_cycle(self, dry_run: bool = True) -> dict[str, Any]:
        transaction_id = self.ledger.new_transaction_id()
        self.ledger.append(transaction_id, "start", "running", "Evolution validation cycle started", {"dry_run": dry_run})

        try:
            git_status = self.git.require_clean()
            self.ledger.append(transaction_id, "git", "passed", "Workspace is clean", git_status.to_dict())
        except Exception as exc:
            self.ledger.append(transaction_id, "git", "failed", str(exc))
            return {"transaction_id": transaction_id, "passed": False, "error": str(exc)}

        validation = self.validator.run_summary()
        self.ledger.append(
            transaction_id,
            "validate",
            "passed" if validation["passed"] else "failed",
            "Validation gate completed",
            validation,
        )

        if dry_run:
            self.ledger.append(transaction_id, "finish", "passed", "Dry-run cycle completed without code changes")
            return {"transaction_id": transaction_id, "dry_run": True, **validation}

        self.ledger.append(
            transaction_id,
            "finish",
            "blocked",
            "Mutation mode is not implemented yet; no changes were applied",
        )
        return {
            "transaction_id": transaction_id,
            "dry_run": False,
            "passed": False,
            "error": "Mutation mode is not implemented yet.",
            "results": validation["results"],
        }





    def update_prompt_asset(
        self,
        prompt_id: str,
        template: str,
        rationale: str = "",
        proposal_id: str | None = None,
    ) -> dict[str, Any]:
        """Update a prompt asset version and record the mutation."""
        transaction_id = self.ledger.new_transaction_id("prompt")
        prompt = self.prompt_registry.update_template(
            prompt_id,
            template,
            rationale=rationale,
            metadata={"proposal_id": proposal_id} if proposal_id else None,
        )
        if proposal_id:
            self.proposal_store.update_status(
                proposal_id,
                ProposalStatus.APPLIED,
                metadata={"applied_transaction_id": transaction_id},
            )
        payload = {"prompt": prompt.to_dict(), "proposal_id": proposal_id, "rationale": rationale}
        self.ledger.append(transaction_id, "prompt-update", "applied", f"Updated prompt {prompt_id}", payload)
        return {"transaction_id": transaction_id, **payload}

    def update_role_asset(
        self,
        role_id: str,
        responsibilities: list[str] | None = None,
        capabilities: list[str] | None = None,
        constraints: list[str] | None = None,
        rationale: str = "",
        proposal_id: str | None = None,
    ) -> dict[str, Any]:
        """Update a role asset version and record the mutation."""
        transaction_id = self.ledger.new_transaction_id("role")
        role = self.role_registry.update_role(
            role_id,
            responsibilities=responsibilities,
            capabilities=capabilities,
            constraints=constraints,
            rationale=rationale,
            metadata={"proposal_id": proposal_id} if proposal_id else None,
        )
        if proposal_id:
            self.proposal_store.update_status(
                proposal_id,
                ProposalStatus.APPLIED,
                metadata={"applied_transaction_id": transaction_id},
            )
        payload = {"role": role.to_dict(), "proposal_id": proposal_id, "rationale": rationale}
        self.ledger.append(transaction_id, "role-update", "applied", f"Updated role {role_id}", payload)
        return {"transaction_id": transaction_id, **payload}


    def update_memory_policy_asset(
        self,
        policy_id: str,
        retention_days: int | None = None,
        summarize_after_messages: int | None = None,
        importance_threshold: int | None = None,
        rules: list[str] | None = None,
        rationale: str = "",
        proposal_id: str | None = None,
    ) -> dict[str, Any]:
        """Update a memory policy asset version and record the mutation."""
        transaction_id = self.ledger.new_transaction_id("memory")
        policy = self.memory_policy_registry.update_policy(
            policy_id,
            retention_days=retention_days,
            summarize_after_messages=summarize_after_messages,
            importance_threshold=importance_threshold,
            rules=rules,
            rationale=rationale,
            metadata={"proposal_id": proposal_id} if proposal_id else None,
        )
        if proposal_id:
            self.proposal_store.update_status(
                proposal_id,
                ProposalStatus.APPLIED,
                metadata={"applied_transaction_id": transaction_id},
            )
        payload = {"memory_policy": policy.to_dict(), "proposal_id": proposal_id, "rationale": rationale}
        self.ledger.append(transaction_id, "memory-policy-update", "applied", f"Updated memory policy {policy_id}", payload)
        return {"transaction_id": transaction_id, **payload}



    def _asset_paths(self) -> list[Path]:
        return [
            self.prompt_registry.path,
            self.role_registry.path,
            self.memory_policy_registry.path,
            self.proposal_store.path,
            self.report_store.path,
        ]

    def _snapshot_asset_files(self) -> dict[str, str | None]:
        snapshots = {}
        for path in self._asset_paths():
            snapshots[str(path)] = path.read_text(encoding="utf-8") if path.exists() else None
        return snapshots

    def _restore_asset_files(self, snapshots: dict[str, str | None]) -> None:
        for raw_path, content in snapshots.items():
            path = Path(raw_path)
            if content is None:
                if path.exists():
                    path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

    def _validate_or_rollback(
        self,
        transaction_id: str,
        result: dict[str, Any],
        snapshots: dict[str, str | None],
        proposal_id: str,
        validate: bool,
    ) -> dict[str, Any]:
        if not validate:
            result["validation"] = {"skipped": True}
            return result

        validation = self.validator.run_summary()
        result["validation"] = validation
        if validation["passed"]:
            self.ledger.append(
                transaction_id,
                "validate",
                "passed",
                f"Validated applied proposal {proposal_id}",
                validation,
            )
            report = self.report_store.append(
                transaction_id,
                "proposal_apply",
                "passed",
                f"Applied and validated proposal {proposal_id}",
                {"proposal_id": proposal_id, "validation": validation},
            )
            result["report"] = report.to_dict()
            return result

        self._restore_asset_files(snapshots)
        self.proposal_store.update_status(
            proposal_id,
            ProposalStatus.APPROVED,
            metadata={"rollback_transaction_id": transaction_id, "rollback_reason": "validation_failed"},
        )
        payload = {"proposal_id": proposal_id, "validation": validation}
        self.ledger.append(
            transaction_id,
            "rollback",
            "failed",
            f"Rolled back proposal {proposal_id} after validation failure",
            payload,
        )
        report = self.report_store.append(
            transaction_id,
            "proposal_apply",
            "failed",
            f"Rolled back proposal {proposal_id} after validation failure",
            payload,
        )
        return {
            "transaction_id": transaction_id,
            "status": "failed",
            "proposal_id": proposal_id,
            "rolled_back": True,
            "validation": validation,
            "report": report.to_dict(),
        }

    def propose_prompt_update(
        self,
        prompt_id: str,
        template: str,
        goal: str,
        rationale: str = "",
        risk: str = "medium",
    ) -> dict[str, Any]:
        """Create an applicable proposal for a concrete prompt asset mutation."""
        transaction_id = self.ledger.new_transaction_id("plan")
        target = next(target for target in built_in_targets() if target.domain == EvolutionDomain.PROMPTS)
        prompt = self.prompt_registry.get(prompt_id)
        proposal = EvolutionProposal(
            target=target,
            goal=goal,
            rationale=rationale or f"Update prompt asset {prompt_id} through the governed proposal flow.",
            risk=risk,
            metadata={
                "operation": "prompt_update",
                "prompt_id": prompt_id,
                "current_version": prompt.version if prompt else None,
                "template": template,
            },
        )
        self.proposal_store.add(proposal)
        payload = {"proposal": proposal.to_dict()}
        self.ledger.append(transaction_id, "plan", "proposed", f"Created prompt update proposal for {prompt_id}", payload)
        return {"transaction_id": transaction_id, **payload}

    def propose_prompt_update_with_llm(
        self,
        prompt_id: str,
        goal: str,
        instructions: str = "",
        rationale: str = "",
        risk: str = "medium",
    ) -> dict[str, Any]:
        """Use the configured LLM to draft an applicable prompt update proposal."""
        prompt = self.prompt_registry.get(prompt_id)
        current_template = prompt.template if prompt else ""
        messages = [
            {
                "role": "system",
                "content": (
                    "You draft AgentCrew prompt templates. Return only the new prompt template text. "
                    "Do not include markdown fences, explanations, or approval text. Preserve useful placeholders."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Prompt id: {prompt_id}\n"
                    f"Goal: {goal}\n"
                    f"Additional instructions: {instructions or 'None'}\n\n"
                    f"Current template:\n{current_template}"
                ),
            },
        ]
        response = self._get_llm_provider().complete(messages)
        template = response.content.strip()
        if not template:
            raise ValueError("LLM returned an empty prompt template.")
        result = self.propose_prompt_update(
            prompt_id,
            template,
            goal=goal,
            rationale=rationale or f"LLM-drafted prompt update for {prompt_id}.",
            risk=risk,
        )
        proposal = self.proposal_store.get(result["proposal"]["proposal_id"])
        if proposal is not None:
            proposal.metadata.update(
                {
                    "llm_drafted": True,
                    "llm_provider": response.provider,
                    "llm_model": response.model,
                    "llm_instructions": instructions,
                }
            )
            proposals = self.proposal_store.load()
            for index, item in enumerate(proposals):
                if item.proposal_id == proposal.proposal_id:
                    proposals[index] = proposal
                    break
            self.proposal_store.save(proposals)
            result["proposal"] = proposal.to_dict()
        self.ledger.append(
            result["transaction_id"],
            "llm-draft",
            "proposed",
            f"LLM drafted prompt update proposal for {prompt_id}",
            {"proposal_id": result["proposal"]["proposal_id"], "llm": response.to_dict()},
        )
        return result


    def propose_role_update(
        self,
        role_id: str,
        goal: str,
        responsibilities: list[str] | None = None,
        capabilities: list[str] | None = None,
        constraints: list[str] | None = None,
        rationale: str = "",
        risk: str = "medium",
    ) -> dict[str, Any]:
        """Create an applicable proposal for a concrete role asset mutation."""
        transaction_id = self.ledger.new_transaction_id("plan")
        target = next(target for target in built_in_targets() if target.domain == EvolutionDomain.ROLES)
        role = self.role_registry.get(role_id)
        proposal = EvolutionProposal(
            target=target,
            goal=goal,
            rationale=rationale or f"Update role asset {role_id} through the governed proposal flow.",
            risk=risk,
            metadata={
                "operation": "role_update",
                "role_id": role_id,
                "current_version": role.version if role else None,
                "responsibilities": responsibilities,
                "capabilities": capabilities,
                "constraints": constraints,
            },
        )
        self.proposal_store.add(proposal)
        payload = {"proposal": proposal.to_dict()}
        self.ledger.append(transaction_id, "plan", "proposed", f"Created role update proposal for {role_id}", payload)
        return {"transaction_id": transaction_id, **payload}

    def propose_memory_policy_update(
        self,
        policy_id: str,
        goal: str,
        retention_days: int | None = None,
        summarize_after_messages: int | None = None,
        importance_threshold: int | None = None,
        rules: list[str] | None = None,
        rationale: str = "",
        risk: str = "medium",
    ) -> dict[str, Any]:
        """Create an applicable proposal for a concrete memory policy mutation."""
        transaction_id = self.ledger.new_transaction_id("plan")
        target = next(target for target in built_in_targets() if target.domain == EvolutionDomain.MEMORY)
        policy = self.memory_policy_registry.get(policy_id)
        proposal = EvolutionProposal(
            target=target,
            goal=goal,
            rationale=rationale or f"Update memory policy asset {policy_id} through the governed proposal flow.",
            risk=risk,
            metadata={
                "operation": "memory_policy_update",
                "policy_id": policy_id,
                "current_version": policy.version if policy else None,
                "retention_days": retention_days,
                "summarize_after_messages": summarize_after_messages,
                "importance_threshold": importance_threshold,
                "rules": rules,
            },
        )
        self.proposal_store.add(proposal)
        payload = {"proposal": proposal.to_dict()}
        self.ledger.append(transaction_id, "plan", "proposed", f"Created memory policy update proposal for {policy_id}", payload)
        return {"transaction_id": transaction_id, **payload}

    def apply_proposal(self, proposal_id: str, validate: bool = True) -> dict[str, Any]:
        """Apply an approved proposal when it contains a supported operation."""
        proposal = self.proposal_store.get(proposal_id)
        if proposal is None:
            raise KeyError(f"Proposal not found: {proposal_id}")
        if proposal.status != ProposalStatus.APPROVED:
            raise ValueError(f"Proposal must be approved before apply: {proposal.status.value}")

        operation = proposal.metadata.get("operation")
        snapshots = self._snapshot_asset_files()
        if operation == "prompt_update":
            result = self.update_prompt_asset(
                proposal.metadata["prompt_id"],
                proposal.metadata["template"],
                rationale=proposal.rationale,
                proposal_id=proposal.proposal_id,
            )
            return self._validate_or_rollback(result["transaction_id"], result, snapshots, proposal_id, validate)
        if operation == "role_update":
            result = self.update_role_asset(
                proposal.metadata["role_id"],
                responsibilities=proposal.metadata.get("responsibilities"),
                capabilities=proposal.metadata.get("capabilities"),
                constraints=proposal.metadata.get("constraints"),
                rationale=proposal.rationale,
                proposal_id=proposal.proposal_id,
            )
            return self._validate_or_rollback(result["transaction_id"], result, snapshots, proposal_id, validate)
        if operation == "memory_policy_update":
            result = self.update_memory_policy_asset(
                proposal.metadata["policy_id"],
                retention_days=proposal.metadata.get("retention_days"),
                summarize_after_messages=proposal.metadata.get("summarize_after_messages"),
                importance_threshold=proposal.metadata.get("importance_threshold"),
                rules=proposal.metadata.get("rules"),
                rationale=proposal.rationale,
                proposal_id=proposal.proposal_id,
            )
            return self._validate_or_rollback(result["transaction_id"], result, snapshots, proposal_id, validate)

        transaction_id = self.ledger.new_transaction_id("apply")
        payload = {"proposal": proposal.to_dict(), "operation": operation}
        self.ledger.append(
            transaction_id,
            "apply",
            "blocked",
            f"No applicator registered for proposal operation: {operation}",
            payload,
        )
        return {"transaction_id": transaction_id, "status": "blocked", **payload}

    def proposals_summary(self) -> dict[str, Any]:
        """Return all stored evolution proposals grouped by status/domain."""
        return self.proposal_store.summarize()

    def set_proposal_status(
        self,
        proposal_id: str,
        status: str,
        reason: str = "",
    ) -> dict[str, Any]:
        """Approve, reject, or otherwise update a proposal without applying it."""
        transaction_id = self.ledger.new_transaction_id("proposal")
        updated = self.proposal_store.update_status(
            proposal_id,
            ProposalStatus(status),
            metadata={"reason": reason} if reason else None,
        )
        payload = {"proposal": updated.to_dict(), "reason": reason}
        self.ledger.append(
            transaction_id,
            "proposal-status",
            updated.status.value,
            f"Proposal {proposal_id} marked {updated.status.value}",
            payload,
        )
        return {"transaction_id": transaction_id, **payload}

    def assets_summary(self) -> dict[str, Any]:
        """Return current versioned role and prompt assets."""
        return {
            "prompts": self.prompt_registry.summarize(),
            "roles": self.role_registry.summarize(),
            "memory_policies": self.memory_policy_registry.summarize(),
        }

    def seed_assets(self, overwrite: bool = False) -> dict[str, Any]:
        """Seed baseline prompt and role assets for future evolution."""
        prompts = self.prompt_registry.seed(overwrite=overwrite)
        roles = self.role_registry.seed(overwrite=overwrite)
        memory_policies = self.memory_policy_registry.seed(overwrite=overwrite)
        transaction_id = self.ledger.new_transaction_id("asset")
        payload = {
            "overwrite": overwrite,
            "prompt_count": len(prompts),
            "role_count": len(roles),
            "memory_policy_count": len(memory_policies),
            "assets": self.assets_summary(),
            "reports": self.report_store.summarize(),
        }
        self.ledger.append(transaction_id, "assets", "seeded", "Seeded versioned evolution assets", payload)
        return {"transaction_id": transaction_id, **payload}

    def plan_system_evolution(
        self,
        goal: str,
        domains: list[str] | None = None,
        risk: str = "medium",
    ) -> dict[str, Any]:
        """Create non-mutating proposals across roles, prompts, memory, architecture, and code."""
        transaction_id = self.ledger.new_transaction_id("plan")
        selected_domains = {EvolutionDomain(item) for item in domains} if domains else set(EvolutionDomain)
        policies = default_policies()
        proposals: list[EvolutionProposal] = []

        for target in built_in_targets():
            if target.domain not in selected_domains:
                continue
            policy = policies[target.domain]
            proposal = EvolutionProposal(
                target=target,
                goal=goal,
                rationale=(
                    f"Plan how to evolve {target.domain.value} safely while preserving "
                    "validated prior self-evolution results."
                ),
                risk=risk,
                metadata={
                    "policy": policy.to_dict(),
                    "auto_apply_allowed": policy.auto_apply and not policy.requires_review,
                },
            )
            self.proposal_store.add(proposal)
            proposals.append(proposal)

        payload = {
            "goal": goal,
            "domains": sorted(domain.value for domain in selected_domains),
            "risk": risk,
            "proposal_count": len(proposals),
            "proposals": [proposal.to_dict() for proposal in proposals],
        }
        self.ledger.append(transaction_id, "plan", "proposed", "Created system evolution proposals", payload)
        return {"transaction_id": transaction_id, **payload}


    def _display_path(self, path: Path) -> str:
        try:
            path = path.relative_to(self.workspace)
        except ValueError:
            pass
        return str(path).replace("\\", "/")

    def protected_evolution_paths(self) -> list[str]:
        """Return paths that should be protected during upstream synchronization."""
        asset_paths = [
            self.ledger.path,
            self.proposal_store.path,
            self.report_store.path,
            self.prompt_registry.path,
            self.role_registry.path,
            self.memory_policy_registry.path,
        ]
        policy_paths = []
        for policy in default_policies().values():
            policy_paths.extend(policy.protected_paths)
        combined = {self._display_path(Path(path)) for path in asset_paths}
        combined.update(policy_paths)
        return sorted(combined)

    def dirty_protected_paths(self) -> list[str]:
        """Return dirty working-tree entries that touch protected evolution paths."""
        status = self.git.status()
        protected = self.protected_evolution_paths()
        dirty = []
        for line in status.porcelain.splitlines():
            path = line[3:].replace("\\", "/") if len(line) > 3 else line.replace("\\", "/")
            if any(path == item or path.startswith(item.rstrip("/") + "/") for item in protected):
                dirty.append(line)
        return dirty

    def upstream_plan(self, remote: str = "origin") -> dict[str, Any]:
        transaction_id = self.ledger.new_transaction_id("sync")
        status = self.git.status()
        branch = self.git.create_branch_name(transaction_id, prefix="agent/upstream-sync")
        worktree_path = self.workspace / ".agentcrew" / "worktrees" / transaction_id
        metadata = {
            "remote": remote,
            "current_branch": status.branch,
            "current_head": status.head,
            "suggested_branch": branch,
            "fetch_command": self.git.fetch_command(remote),
            "worktree_path": str(worktree_path),
            "worktree_command": self.git.create_worktree_command(branch, worktree_path),
            "protected_paths": self.protected_evolution_paths(),
            "dirty_protected_paths": self.dirty_protected_paths(),
            "integration_steps": [
                "fetch upstream remote",
                "create isolated upstream-sync worktree",
                "merge or rebase upstream inside the isolated worktree",
                "preserve protected evolution assets unless explicitly reviewed",
                "run validation gates before merging back",
            ],
        }
        self.ledger.append(transaction_id, "upstream-plan", "planned", "Prepared upstream sync plan", metadata)
        return {"transaction_id": transaction_id, **metadata}
