"""Tests for self-evolution safety primitives."""
from __future__ import annotations

from AgentCrew.memory.memory_manager import MemoryManager
from AgentCrew.evolution import (
    EvolutionDomain,
    EvolutionLedger,
    EvolutionPipeline,
    EvolutionRecommendation,
    EvolutionRecommender,
    EvolutionReportStore,
    EvolutionScorer,
    MemoryPolicyRegistry,
    PromptAssembler,
    PromptRegistry,
    ProposalStore,
    RoleRegistry,
    ValidationGate,
)


class PassingValidator:
    def run_summary(self):
        return {"passed": True, "results": [{"name": "fake", "passed": True}]}


class FailingValidator:
    def run_summary(self):
        return {"passed": False, "results": [{"name": "fake", "passed": False, "returncode": 1}]}


class CleanGit:
    def status(self):
        class Status:
            branch = "main"
            head = "abc1234"
            clean = True
            porcelain = ""
            remotes = ["origin"]

            def to_dict(self):
                return {
                    "branch": self.branch,
                    "head": self.head,
                    "clean": self.clean,
                    "porcelain": self.porcelain,
                    "remotes": self.remotes,
                }

        return Status()

    def require_clean(self):
        return self.status()

    def create_branch_name(self, transaction_id, prefix="agent/evolve"):
        return f"{prefix}/{transaction_id}"

    def fetch_command(self, remote="origin"):
        return ["git", "fetch", remote]

    def create_worktree_command(self, branch, path):
        return ["git", "worktree", "add", "-b", branch, str(path)]


def test_ledger_appends_and_summarizes(tmp_path):
    ledger = EvolutionLedger(tmp_path / "ledger.jsonl")
    transaction_id = ledger.new_transaction_id()
    ledger.append(transaction_id, "start", "running", "started")
    ledger.append(transaction_id, "finish", "passed", "done")

    summary = ledger.summarize()
    assert summary["event_count"] == 2
    assert summary["latest_transaction_id"] == transaction_id
    assert summary["latest_status"] == "passed"


def test_pipeline_validation_cycle_records_events(tmp_path):
    ledger = EvolutionLedger(tmp_path / "ledger.jsonl")
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=ledger,
        validator=PassingValidator(),
        git_workspace=CleanGit(),
    )

    result = pipeline.run_validation_cycle()
    assert result["passed"] is True
    assert result["dry_run"] is True
    assert ledger.summarize()["event_count"] == 4


def test_pipeline_upstream_plan_is_non_mutating(tmp_path):
    ledger = EvolutionLedger(tmp_path / "ledger.jsonl")
    pipeline = EvolutionPipeline(workspace=tmp_path, ledger=ledger, validator=PassingValidator(), git_workspace=CleanGit())

    plan = pipeline.upstream_plan(remote="upstream")
    assert plan["remote"] == "upstream"
    assert plan["suggested_branch"].startswith("agent/upstream-sync/")
    assert plan["fetch_command"] == ["git", "fetch", "upstream"]
    assert plan["worktree_command"][:3] == ["git", "worktree", "add"]
    assert "data/evolution/proposals.json" in plan["protected_paths"]
    assert "run validation gates before merging back" in plan["integration_steps"]


def test_validation_gate_summary_uses_custom_checks(tmp_path):
    gate = ValidationGate(tmp_path)
    summary = gate.run_summary(checks=[("python", ["python", "-c", "print('ok')"])])
    assert summary["passed"] is True
    assert summary["results"][0]["name"] == "python"


def test_pipeline_plans_system_evolution_domains(tmp_path):
    ledger = EvolutionLedger(tmp_path / "ledger.jsonl")
    store = ProposalStore(tmp_path / "proposals.json")
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=ledger,
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=store,
    )

    plan = pipeline.plan_system_evolution(
        goal="Improve autonomous role, prompt, memory, architecture, and code evolution.",
        domains=["roles", "prompts", "memory"],
        risk="medium",
    )

    assert plan["proposal_count"] == 3
    assert {proposal.target.domain for proposal in store.load()} == {
        EvolutionDomain.ROLES,
        EvolutionDomain.PROMPTS,
        EvolutionDomain.MEMORY,
    }
    assert store.summarize()["statuses"]["proposed"] == 3


def test_prompt_and_role_registries_seed_assets(tmp_path):
    prompt_registry = PromptRegistry(tmp_path / "prompts.json")
    role_registry = RoleRegistry(tmp_path / "roles.json")

    prompts = prompt_registry.seed()
    roles = role_registry.seed()

    assert prompt_registry.summarize()["prompt_count"] == len(prompts)
    assert role_registry.summarize()["role_count"] == len(roles)
    assert any(prompt.prompt_id == "system.agentcrew" for prompt in prompts)
    assert any(role.role_id == "developer" and role.prompt_id == "role.developer" for role in roles)


def test_pipeline_seeds_assets_and_records_ledger(tmp_path):
    ledger = EvolutionLedger(tmp_path / "ledger.jsonl")
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=ledger,
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        prompt_registry=PromptRegistry(tmp_path / "prompts.json"),
        role_registry=RoleRegistry(tmp_path / "roles.json"),
    )

    result = pipeline.seed_assets()
    assert result["prompt_count"] >= 5
    assert result["role_count"] >= 5
    assert ledger.summarize()["latest_status"] == "seeded"
    assert pipeline.assets_summary()["roles"]["role_count"] == result["role_count"]


def test_pipeline_updates_proposal_status(tmp_path):
    ledger = EvolutionLedger(tmp_path / "ledger.jsonl")
    store = ProposalStore(tmp_path / "proposals.json")
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=ledger,
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=store,
    )
    plan = pipeline.plan_system_evolution("Improve prompts", domains=["prompts"])
    proposal_id = plan["proposals"][0]["proposal_id"]

    result = pipeline.set_proposal_status(proposal_id, "approved", reason="safe prompt registry change")

    assert result["proposal"]["status"] == "approved"
    assert store.get(proposal_id).status.value == "approved"
    assert store.summarize()["statuses"]["approved"] == 1
    assert ledger.summarize()["latest_status"] == "approved"


def test_pipeline_updates_prompt_and_role_assets(tmp_path):
    ledger = EvolutionLedger(tmp_path / "ledger.jsonl")
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=ledger,
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        prompt_registry=PromptRegistry(tmp_path / "prompts.json"),
        role_registry=RoleRegistry(tmp_path / "roles.json"),
    )
    pipeline.seed_assets()

    prompt_result = pipeline.update_prompt_asset(
        "role.developer",
        "Implement safe changes with tests, docs, and rollback notes.",
        rationale="increase safety emphasis",
    )
    role_result = pipeline.update_role_asset(
        "developer",
        responsibilities=["implement changes", "write tests", "document rollback notes"],
        capabilities=["coding", "debugging", "safe refactoring"],
        rationale="align developer role with self-evolution safety",
    )

    assert prompt_result["prompt"]["version"] == 2
    assert role_result["role"]["version"] == 2
    assert "rollback notes" in role_result["role"]["responsibilities"][-1]
    assert ledger.summarize()["latest_status"] == "applied"


def test_pipeline_updates_memory_policy_assets(tmp_path):
    ledger = EvolutionLedger(tmp_path / "ledger.jsonl")
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=ledger,
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        memory_policy_registry=MemoryPolicyRegistry(tmp_path / "memory_policies.json"),
    )
    pipeline.seed_assets()

    result = pipeline.update_memory_policy_asset(
        "memory.evolution",
        retention_days=365,
        summarize_after_messages=80,
        importance_threshold=8,
        rules=["retain rollback lessons", "link memories to proposal ids"],
        rationale="strengthen self-evolution memory",
    )

    policy = result["memory_policy"]
    assert policy["version"] == 2
    assert policy["retention_days"] == 365
    assert "rollback lessons" in policy["rules"][0]
    assert ledger.summarize()["latest_status"] == "applied"


def test_prompt_assembler_uses_versioned_assets(tmp_path):
    prompt_registry = PromptRegistry(tmp_path / "prompts.json")
    role_registry = RoleRegistry(tmp_path / "roles.json")
    memory_registry = MemoryPolicyRegistry(tmp_path / "memory_policies.json")
    prompt_registry.seed()
    role_registry.seed()
    memory_registry.seed()
    prompt_registry.update_template("role.developer", "Implement {task} safely.", rationale="test render")

    assembler = PromptAssembler(
        prompt_registry=prompt_registry,
        role_registry=role_registry,
        memory_policy_registry=memory_registry,
    )
    payload = assembler.assemble_role_prompt("developer", variables={"task": "runtime prompts"})

    assert payload["prompt_version"] == 2
    assert "Implement runtime prompts safely." in payload["content"]
    assert "Memory policy:" in payload["content"]


def test_memory_manager_applies_versioned_policy(tmp_path):
    registry = MemoryPolicyRegistry(tmp_path / "memory_policies.json")
    registry.seed()
    registry.update_policy(
        "memory.default",
        importance_threshold=8,
        summarize_after_messages=10,
        rationale="test policy enforcement",
    )
    manager = MemoryManager(
        data_dir=str(tmp_path),
        vector_backend="memory",
        memory_policy_id="memory.default",
        memory_policy_registry=registry,
    )

    skipped = manager.remember("low importance", importance=5)
    kept = manager.remember("high importance", importance=9)
    manager.add_message("user", "hello")
    conversation = manager.get_conversation()

    assert skipped is None
    assert kept is not None
    assert manager.get_memory_policy()["importance_threshold"] == 8
    assert conversation[-1]["metadata"]["memory_policy_id"] == "memory.default"


def test_pipeline_applies_approved_prompt_update_proposal(tmp_path):
    ledger = EvolutionLedger(tmp_path / "ledger.jsonl")
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=ledger,
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        prompt_registry=PromptRegistry(tmp_path / "prompts.json"),
    )
    pipeline.seed_assets()
    proposed = pipeline.propose_prompt_update(
        "role.developer",
        "Implement {task} through approved proposal apply.",
        goal="Make prompt proposal application real",
        rationale="test approved prompt proposal apply",
        risk="low",
    )
    proposal_id = proposed["proposal"]["proposal_id"]
    pipeline.set_proposal_status(proposal_id, "approved", reason="test approval")

    applied = pipeline.apply_proposal(proposal_id)

    assert applied["prompt"]["prompt_id"] == "role.developer"
    assert applied["prompt"]["version"] == 2
    assert pipeline.proposal_store.get(proposal_id).status.value == "applied"
    assert "approved proposal apply" in pipeline.prompt_registry.get("role.developer").template


def test_pipeline_applies_role_and_memory_update_proposals(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        role_registry=RoleRegistry(tmp_path / "roles.json"),
        memory_policy_registry=MemoryPolicyRegistry(tmp_path / "memory_policies.json"),
    )
    pipeline.seed_assets()
    role_proposal = pipeline.propose_role_update(
        "qa",
        goal="Improve QA rollback validation",
        responsibilities=["verify rollback evidence"],
        capabilities=["regression gates"],
        risk="low",
    )["proposal"]["proposal_id"]
    memory_proposal = pipeline.propose_memory_policy_update(
        "memory.default",
        goal="Retain validated evolution lessons longer",
        retention_days=90,
        importance_threshold=6,
        rules=["retain validated lessons"],
        risk="low",
    )["proposal"]["proposal_id"]
    pipeline.set_proposal_status(role_proposal, "approved")
    pipeline.set_proposal_status(memory_proposal, "approved")

    role_result = pipeline.apply_proposal(role_proposal)
    memory_result = pipeline.apply_proposal(memory_proposal)

    assert role_result["role"]["version"] == 2
    assert role_result["role"]["responsibilities"] == ["verify rollback evidence"]
    assert memory_result["memory_policy"]["retention_days"] == 90
    assert pipeline.proposal_store.get(role_proposal).status.value == "applied"
    assert pipeline.proposal_store.get(memory_proposal).status.value == "applied"


def test_apply_proposal_rolls_back_on_validation_failure(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=FailingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        prompt_registry=PromptRegistry(tmp_path / "prompts.json"),
    )
    pipeline.seed_assets()
    original = pipeline.prompt_registry.get("role.developer").template
    proposal_id = pipeline.propose_prompt_update(
        "role.developer",
        "This should roll back.",
        goal="Test rollback",
        risk="low",
    )["proposal"]["proposal_id"]
    pipeline.set_proposal_status(proposal_id, "approved")

    result = pipeline.apply_proposal(proposal_id)

    assert result["status"] == "failed"
    assert result["rolled_back"] is True
    assert pipeline.prompt_registry.get("role.developer").template == original
    assert pipeline.proposal_store.get(proposal_id).status.value == "approved"
    assert pipeline.ledger.summarize()["latest_status"] == "failed"


def test_apply_proposal_can_skip_validation(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=FailingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        prompt_registry=PromptRegistry(tmp_path / "prompts.json"),
    )
    pipeline.seed_assets()
    proposal_id = pipeline.propose_prompt_update(
        "role.developer",
        "This skips validation.",
        goal="Test skip validation",
        risk="low",
    )["proposal"]["proposal_id"]
    pipeline.set_proposal_status(proposal_id, "approved")

    result = pipeline.apply_proposal(proposal_id, validate=False)

    assert result["validation"] == {"skipped": True}
    assert pipeline.prompt_registry.get("role.developer").template == "This skips validation."
    assert pipeline.proposal_store.get(proposal_id).status.value == "applied"


def test_apply_proposal_writes_success_report(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        prompt_registry=PromptRegistry(tmp_path / "prompts.json"),
        report_store=EvolutionReportStore(tmp_path / "reports.jsonl"),
    )
    pipeline.seed_assets()
    proposal_id = pipeline.propose_prompt_update(
        "role.developer",
        "Report success.",
        goal="Test reports",
        risk="low",
    )["proposal"]["proposal_id"]
    pipeline.set_proposal_status(proposal_id, "approved")

    result = pipeline.apply_proposal(proposal_id)

    assert result["report"]["status"] == "passed"
    reports = pipeline.report_store.summarize()
    assert reports["report_count"] == 1
    assert reports["statuses"]["passed"] == 1


def test_evolution_scorer_recommends_keep_and_rework(tmp_path):
    store = EvolutionReportStore(tmp_path / "reports.jsonl")
    passed = store.append(
        "tx-pass",
        "proposal_apply",
        "passed",
        "Applied and validated proposal",
        {"proposal_id": "proposal-pass", "validation": {"results": [{"passed": True}, {"passed": True}]}},
    )
    failed = store.append(
        "tx-fail",
        "proposal_apply",
        "failed",
        "Rolled back proposal after validation failure",
        {"proposal_id": "proposal-fail", "validation": {"results": [{"passed": False}]}},
    )

    scorer = EvolutionScorer(store)
    passed_score = scorer.score_report(passed)
    failed_score = scorer.score_report(failed)
    summary = scorer.score_recent()

    assert passed_score.recommendation == "keep"
    assert failed_score.recommendation == "rollback_or_rework"
    assert summary["recommendations"]["keep"] == 1
    assert summary["recommendations"]["rollback_or_rework"] == 1


def test_pipeline_scores_reports(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        report_store=EvolutionReportStore(tmp_path / "reports.jsonl"),
    )
    pipeline.report_store.append("tx", "proposal_apply", "passed", "ok", {"validation": {"results": [{"passed": True}]}})

    summary = pipeline.score_reports()

    assert summary["report_count"] == 1
    assert summary["scores"][0]["recommendation"] == "keep"


def test_evolution_recommender_prioritizes_failures(tmp_path):
    store = EvolutionReportStore(tmp_path / "reports.jsonl")
    store.append("tx-pass", "proposal_apply", "passed", "ok", {"validation": {"results": [{"passed": True}]}})
    store.append("tx-fail", "proposal_apply", "failed", "rolled back", {"validation": {"results": [{"passed": False}]}})

    recommender = EvolutionRecommender(EvolutionScorer(store))
    result = recommender.recommend()

    assert result["next_action"] == "rework_failed_evolutions"
    assert any(item["priority"] == "high" for item in result["recommendations"])


def test_pipeline_recommends_next_actions(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        report_store=EvolutionReportStore(tmp_path / "reports.jsonl"),
    )
    pipeline.report_store.append("tx", "proposal_apply", "passed", "ok", {"validation": {"results": [{"passed": True}]}})

    result = pipeline.recommend_next_actions()

    assert result["next_action"] == "preserve_and_monitor"
    assert result["recommendations"][0]["action"] == "keep"


def test_pipeline_creates_followup_proposals_from_recommendations(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        report_store=EvolutionReportStore(tmp_path / "reports.jsonl"),
    )
    pipeline.report_store.append(
        "tx-pass",
        "proposal_apply",
        "passed",
        "ok",
        {"proposal_id": "proposal-pass", "validation": {"results": [{"passed": True}]}},
    )
    failed_report = pipeline.report_store.append(
        "tx-fail",
        "proposal_apply",
        "failed",
        "rolled back",
        {"proposal_id": "proposal-fail", "validation": {"results": [{"passed": False}]}},
    )

    result = pipeline.create_followup_proposals()

    assert result["proposal_count"] == 1
    proposal = result["proposals"][0]
    assert proposal["target"]["domain"] == EvolutionDomain.CODE.value
    assert proposal["risk"] == "high"
    assert proposal["metadata"]["operation"] == "followup_plan"
    assert proposal["metadata"]["source_report_id"] == failed_report.report_id
    assert proposal["metadata"]["source_proposal_id"] == "proposal-fail"
    assert proposal["metadata"]["auto_apply_allowed"] is False
    assert pipeline.proposal_store.summarize()["proposal_count"] == 1


def test_pipeline_skips_followup_when_recommendations_are_keep(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        report_store=EvolutionReportStore(tmp_path / "reports.jsonl"),
    )
    pipeline.report_store.append(
        "tx-pass",
        "proposal_apply",
        "passed",
        "ok",
        {"proposal_id": "proposal-pass", "validation": {"results": [{"passed": True}, {"passed": True}]}},
    )

    result = pipeline.create_followup_proposals()

    assert result["proposal_count"] == 0
    assert pipeline.proposal_store.summarize()["proposal_count"] == 0
    assert pipeline.ledger.summarize()["latest_status"] == "skipped"


def test_pipeline_deduplicates_followup_proposals_by_report(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        report_store=EvolutionReportStore(tmp_path / "reports.jsonl"),
    )
    pipeline.report_store.append(
        "tx-fail",
        "proposal_apply",
        "failed",
        "rolled back",
        {"proposal_id": "proposal-fail", "validation": {"results": [{"passed": False}]}},
    )

    first = pipeline.create_followup_proposals()
    second = pipeline.create_followup_proposals()

    assert first["proposal_count"] == 1
    assert second["proposal_count"] == 0
    assert second["skipped_count"] == 1
    assert pipeline.proposal_store.summarize()["proposal_count"] == 1


def test_pipeline_limits_followup_proposals_by_budget(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        report_store=EvolutionReportStore(tmp_path / "reports.jsonl"),
    )
    for index in range(3):
        pipeline.report_store.append(
            f"tx-fail-{index}",
            "proposal_apply",
            "failed",
            "rolled back",
            {"proposal_id": f"proposal-fail-{index}", "validation": {"results": [{"passed": False}]}},
        )

    result = pipeline.create_followup_proposals(max_proposals=2)

    assert result["proposal_count"] == 2
    assert result["skipped_count"] == 1
    assert result["skipped"][0]["reason"] == "follow-up proposal budget exhausted"
    assert pipeline.proposal_store.summarize()["proposal_count"] == 2


def test_autonomous_loop_scores_apply_reports_and_creates_followups(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        report_store=EvolutionReportStore(tmp_path / "reports.jsonl"),
    )
    pipeline.report_store.append(
        "tx-fail",
        "proposal_apply",
        "failed",
        "rolled back",
        {"proposal_id": "proposal-fail", "validation": {"results": [{"passed": False}]}},
    )

    result = pipeline.run_autonomous_loop()

    assert result["validation"]["passed"] is True
    assert result["scores"]["report_count"] == 1
    assert result["scores"]["report_type"] == "proposal_apply"
    assert result["followup"]["proposal_count"] == 1
    assert "created 1 follow-up proposals" in result["summary"]
    assert result["report"]["report_type"] == "evolution_loop"
    assert result["report"]["summary"] == result["summary"]


def test_autonomous_loop_blocks_followups_when_validation_fails(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=FailingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        report_store=EvolutionReportStore(tmp_path / "reports.jsonl"),
    )
    pipeline.report_store.append(
        "tx-fail",
        "proposal_apply",
        "failed",
        "rolled back",
        {"proposal_id": "proposal-fail", "validation": {"results": [{"passed": False}]}},
    )

    result = pipeline.run_autonomous_loop()

    assert result["validation"]["passed"] is False
    assert result["followup"]["blocked_reason"] == "validation_failed"
    assert pipeline.proposal_store.summarize()["proposal_count"] == 0


def test_evolution_snapshot_fingerprints_protected_state(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "data" / "evolution" / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "data" / "evolution" / "proposals.json"),
        prompt_registry=PromptRegistry(tmp_path / "data" / "evolution" / "prompts.json"),
        role_registry=RoleRegistry(tmp_path / "data" / "evolution" / "roles.json"),
        report_store=EvolutionReportStore(tmp_path / "data" / "evolution" / "reports.jsonl"),
    )
    pipeline.seed_assets()

    first = pipeline.evolution_snapshot()
    pipeline.update_prompt_asset("role.developer", "Changed prompt.")
    second = pipeline.evolution_snapshot()

    assert first["fingerprint"] != second["fingerprint"]
    assert any(item["path"] == "data/evolution/prompts.json" for item in second["path_states"])
    assert pipeline.ledger.summarize()["latest_status"] == "recorded"


class DraftLLMProvider:
    provider_name = "test-draft"
    model = "draft-model"

    def complete(self, messages, **kwargs):
        from AgentCrew.llm import LLMResponse

        return LLMResponse(
            content="Drafted template for {task} with verification notes.",
            provider=self.provider_name,
            model=self.model,
        )


def test_pipeline_uses_llm_to_draft_prompt_proposal(tmp_path):
    pipeline = EvolutionPipeline(
        workspace=tmp_path,
        ledger=EvolutionLedger(tmp_path / "ledger.jsonl"),
        validator=PassingValidator(),
        git_workspace=CleanGit(),
        proposal_store=ProposalStore(tmp_path / "proposals.json"),
        prompt_registry=PromptRegistry(tmp_path / "prompts.json"),
        llm_provider=DraftLLMProvider(),
    )
    pipeline.seed_assets()

    result = pipeline.propose_prompt_update_with_llm(
        "role.developer",
        goal="Improve developer validation behavior",
        instructions="Mention rollback evidence.",
        risk="low",
    )

    proposal = result["proposal"]
    assert proposal["metadata"]["operation"] == "prompt_update"
    assert proposal["metadata"]["template"] == "Drafted template for {task} with verification notes."
    assert proposal["metadata"]["llm_drafted"] is True
    assert proposal["metadata"]["llm_provider"] == "test-draft"
    assert proposal["metadata"]["llm_model"] == "draft-model"
    assert pipeline.ledger.summarize()["events"][-1]["phase"] == "llm-draft"

