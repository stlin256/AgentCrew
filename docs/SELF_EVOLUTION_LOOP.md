# Self-Evolution Loop

AgentCrew now includes a minimal, safety-first self-evolution loop. The first implementation is intentionally non-mutating: it records transactions, checks Git cleanliness, runs validation gates, and prepares upstream sync plans without changing source files.

## Goals

- Make every evolution attempt auditable through an append-only ledger.
- Keep automatic changes out of the main workspace until validation passes.
- Provide deterministic validation gates before accepting future patches.
- Prepare upstream sync work without overwriting local self-evolution results.

## Components

| Module | Purpose |
| --- | --- |
| `AgentCrew.evolution.ledger` | JSONL transaction ledger for evolution events. |
| `AgentCrew.evolution.validator` | Compile, test, import, and CLI validation gates. |
| `AgentCrew.evolution.git_ops` | Git status and safe command planning helpers. |
| `AgentCrew.evolution.pipeline` | Orchestrates status, validation cycles, and upstream plans. |

## CLI

Show the current Git and ledger status:

```bash
AgentCrew evolve status
AgentCrew evolve status --json
```

Run a validation-only evolution cycle:

```bash
AgentCrew evolve run
AgentCrew evolve run --json
```

Prepare a non-mutating upstream sync plan:

```bash
AgentCrew upstream plan --remote origin
AgentCrew upstream plan --remote upstream --json
```

## Ledger

The default ledger path is:

```text
data/evolution/ledger.jsonl
```

Each line is a JSON event containing a transaction id, phase, status, message, metadata, and timestamp.

## Safety Rules

- `evolve run` requires a clean workspace, ignoring only `.claude/` as a local tool directory.
- Default validation runs `compileall`, `pytest`, package import, and CLI smoke checks.
- `--apply` is reserved but currently blocked. Mutation mode will only be enabled after worktree isolation and rollback support are implemented.
- `upstream plan` does not fetch or merge; it only records the suggested commands and branch name.

## Next Iterations

1. Add approval and promotion from proposals into isolated worktree patches.
2. Add mutation policies for low-risk edits.
3. Add patch generation and rollback records.
4. Add three-way upstream integration branches.
5. Promote successful validation cycles into reviewed commits or pull requests.


## System Evolution Domains

AgentCrew treats self-evolution as more than code repair. The evolution model now includes these domains:

| Domain | What can evolve | Initial safety posture |
| --- | --- | --- |
| `roles` | Agent roles, responsibilities, team composition, role metadata. | Proposal-only, review required. |
| `prompts` | System prompts, role prompts, planning instructions, evaluation rubrics. | Proposal-only, review required. |
| `memory` | Memory schema, retention rules, summarization, vector backend behavior. | Proposal-only, review required. |
| `architecture` | Module boundaries, public APIs, plugin surfaces, orchestration topology. | Proposal-only, review required. |
| `code` | Source code, tests, validation commands, docs tied to behavior. | Proposal-only, validation and review required. |

Create proposals without mutating files:

```bash
AgentCrew evolve plan "Improve autonomous prompt and memory evolution"
AgentCrew evolve plan "Refine developer and QA responsibilities" --domain roles --domain prompts --json
```

The proposal store defaults to:

```text
data/evolution/proposals.json
```

Each proposal records the target, goal, rationale, risk, policy metadata, and status. Later iterations can promote approved proposals into isolated worktree patches.


## Versioned Role and Prompt Assets

Roles and prompts are now modeled as versioned assets before they are allowed to mutate runtime behavior. This creates a safe staging layer for automatic role redesign and prompt evolution.

Seed or inspect baseline assets:

```bash
AgentCrew evolve assets
AgentCrew evolve assets --seed
AgentCrew evolve assets --seed --overwrite --json
```

Default asset files:

```text
data/evolution/prompts.json
data/evolution/roles.json
```

The prompt registry stores system and role prompt templates with versions, scopes, variables, descriptions, and metadata. The role registry stores role responsibilities, capabilities, constraints, linked prompt ids, and versions. Future evolution cycles can propose changes to these registries before applying them to runtime teams.


## Proposal Approval Flow

Self-evolution proposals can now move through an auditable approval flow before any future mutation is allowed:

```bash
AgentCrew evolve proposals
AgentCrew evolve approve proposal-abc123 --reason "Low-risk prompt improvement"
AgentCrew evolve reject proposal-def456 --reason "Conflicts with current architecture"
```

Approval does not apply changes yet. It records intent in the proposal store and ledger so a later isolated worktree/apply step can promote only reviewed proposals.


## Asset Mutation Flow

Prompt and role assets can now evolve as versioned data before the runtime is wired to consume them directly. This lets AgentCrew safely trial system prompt and role changes without editing source code constants first.

```bash
AgentCrew evolve prompt-update role.developer --template "Implement safe changes with tests and rollback notes." --rationale "Increase self-evolution safety"
AgentCrew evolve role-update developer --responsibility "implement changes" --responsibility "write tests" --responsibility "document rollback notes" --capability "safe refactoring"
```

If the update comes from an approved proposal, pass `--proposal-id`; the proposal is marked `applied` and linked to the mutation transaction.


## Memory Policy Mutation Flow

Memory behavior is now also a versioned evolution asset. AgentCrew can evolve retention, summarization thresholds, importance thresholds, and explicit memory rules before wiring those policies into runtime memory managers.

```bash
AgentCrew evolve memory-update memory.evolution --retention-days 365 --summarize-after-messages 80 --importance-threshold 8 --rule "retain rollback lessons" --rule "link memories to proposal ids"
```

The default memory policy file is:

```text
data/evolution/memory_policies.json
```


## Runtime Asset Adoption

Agent teams can now read versioned role assets, and prompts can be assembled from the current prompt, role, and memory policy registries.

```bash
AgentCrew evolve prompt-build developer --var task="runtime prompts"
AgentCrew evolve prompt-build developer --json
```

This is the first bridge from stored self-evolution assets into runtime behavior: evolved role metadata can appear in `AgentTeam` status, and evolved prompt templates can be assembled for agents without editing source constants.


## Upstream Synchronization Protection

`AgentCrew upstream plan` now includes protected evolution paths, a suggested isolated worktree branch, and safe integration steps. The plan is intentionally non-mutating: it does not fetch, merge, or rebase by itself.

Protected paths include the evolution ledger, proposal store, prompt registry, role registry, memory policy registry, and domain-level protected paths from `EvolutionPolicy`.

```bash
AgentCrew upstream plan --remote origin
AgentCrew upstream plan --remote upstream --json
```

A safe upstream update should happen in an isolated `agent/upstream-sync/<transaction>` branch/worktree, preserve protected evolution assets unless explicitly reviewed, and run validation gates before merging back.


## Task Execution Prompt Context

`TaskExecutor` now builds a `runtime_context` for each task before invoking a registered handler. The context includes the inferred or explicit `role_id`, the task assignee, and an assembled prompt payload when versioned prompt assets are available.

```python
executor.create_task(
    "Implement feature",
    task_type="development",
    metadata={"role_id": "developer", "memory_policy_id": "memory.default"},
)
```

Handlers can read `task.metadata["runtime_context"]` to see the role prompt, prompt versions, system prompt version, and memory policy version used for that execution.


## Runtime Memory Policy Adoption

`MemoryManager` can now load a versioned memory policy and enforce it at runtime. Memories below the active `importance_threshold` are skipped, while stored memories and short-term messages are tagged with the active policy id and version.

```python
from AgentCrew.memory.memory_manager import MemoryManager

memory = MemoryManager(data_dir="data", vector_backend="memory", memory_policy_id="memory.evolution")
print(memory.get_memory_policy())
```

This connects memory evolution assets to real retention behavior instead of only recording policy changes.


## Approved Proposal Application

Prompt updates can now move through a full proposal lifecycle: propose, approve, and apply. Application is limited to registered applicators; unsupported proposal operations are recorded as blocked instead of mutating anything.

```bash
AgentCrew evolve prompt-propose role.developer --goal "Improve developer safety" --template "Implement {task} with validation and rollback notes."
AgentCrew evolve approve proposal-abc123 --reason "Reviewed prompt change"
AgentCrew evolve apply proposal-abc123
```

When applied, the prompt asset version is incremented, the proposal is marked `applied`, and the ledger records the mutation transaction.


Role and memory proposals use the same apply gate:

```bash
AgentCrew evolve role-propose qa --goal "Improve QA rollback validation" --responsibility "verify rollback evidence"
AgentCrew evolve memory-propose memory.default --goal "Retain validated lessons" --retention-days 90 --importance-threshold 6
AgentCrew evolve approve proposal-abc123
AgentCrew evolve apply proposal-abc123
```

This extends proposal application beyond prompts while preserving the same approval requirement and ledger audit trail.


## LLM-Drafted Prompt Proposals

When an LLM provider is configured, AgentCrew can draft a prompt update and immediately place it into the same governed proposal flow:

```bash
AgentCrew evolve llm-prompt-propose role.developer --goal "Improve validation behavior" --instructions "Mention rollback evidence"
AgentCrew evolve approve proposal-abc123 --reason "Reviewed LLM draft"
AgentCrew evolve apply proposal-abc123
```

The LLM output is treated only as a draft. AgentCrew records the provider, model, and drafting instructions in proposal metadata, but the proposal still requires explicit approval before application.


## Transactional Apply and Rollback

`evolve apply` now snapshots evolution asset files before mutating them. After the proposal is applied, the validation gate runs. If validation fails, AgentCrew restores the asset snapshots, returns the proposal to `approved`, and records a rollback event in the ledger.

```bash
AgentCrew evolve apply proposal-abc123
AgentCrew evolve apply proposal-abc123 --no-validate
```

Use `--no-validate` only for explicitly controlled situations; the default is to validate and roll back on failure.


## Evolution Reports

Successful and failed proposal applications now write automation-friendly reports to `data/evolution/reports.jsonl`.

```bash
AgentCrew evolve reports
AgentCrew evolve reports --json
```

Reports summarize apply outcomes, validation results, rollback status, and proposal ids so future scoring or autonomous decision logic can reason over past evolution attempts.


## Evolution Scoring

Reports can be scored to decide whether an evolution should be kept, iterated, or rolled back/reworked.

```bash
AgentCrew evolve score
AgentCrew evolve score --json
```

The current scorer uses report status, validation checks, proposal linkage, and rollback signals to produce a 0-100 score with one of these recommendations:

- `keep`
- `iterate`
- `rollback_or_rework`

This gives future autonomous loops a machine-readable decision signal instead of only raw logs.


## Evolution Recommendations

Scores are converted into concrete next-action recommendations:

```bash
AgentCrew evolve recommend
AgentCrew evolve recommend --json
```

Recommendations prioritize failed or rolled-back evolutions, suggest follow-up iterations for middling scores, and preserve high-scoring changes while monitoring future reports.


## Follow-up Proposal Generation

Recommendations can now be converted back into governed proposals, closing the observe -> score -> recommend -> propose loop without automatically mutating code.

```bash
AgentCrew evolve follow-up
AgentCrew evolve follow-up --json
AgentCrew evolve follow-up --limit 10
AgentCrew evolve follow-up --max-proposals 2
```

`keep` recommendations are skipped. `plan_followup` recommendations create architecture follow-up proposals, while `rollback_or_rework` recommendations create high-risk code rework proposals. Every generated proposal records the source report, transaction, original proposal id when available, score evidence, and `auto_apply_allowed=false` so human or higher-level policy review remains required before mutation.

Follow-up generation is idempotent per source report or transaction: rerunning the command skips sources that already have a `followup_plan` proposal, which lets scheduled loops run safely without flooding the proposal store.

Use `--max-proposals` to cap how many follow-up proposals one run may create. Sources beyond the budget are recorded as skipped with `follow-up proposal budget exhausted`.


## Autonomous Loop Iteration

`evolve loop` runs one guarded self-evolution loop iteration:

```bash
AgentCrew evolve loop
AgentCrew evolve loop --json
AgentCrew evolve loop --limit 10
AgentCrew evolve loop --max-followups 2
```

The loop validates the workspace, scores recent `proposal_apply` reports, produces recommendations, and creates any missing follow-up proposals. It also writes an `evolution_loop` report, but scoring intentionally ignores loop reports and only scores proposal application reports. This prevents recursive bookkeeping noise from steering the next iteration.

If validation fails, the loop records the blocked iteration and skips follow-up proposal generation. The command is therefore safe for scheduled automation: it observes and plans, but it does not approve or apply mutations.

Each loop report includes a compact summary with validation status, scored report count, next action, created follow-up proposal count, and duplicate skip count. This makes long-running loops auditable from `AgentCrew evolve reports` without parsing the full JSON payload.


## Evolution State Snapshots

Before upstream synchronization or larger self-modification runs, record a fingerprinted snapshot of protected evolution state:

```bash
AgentCrew evolve snapshot
AgentCrew evolve snapshot --json
```

The snapshot hashes protected evolution files and directories, records current assets, proposals, and reports, and appends a ledger event. Comparing snapshot fingerprints before and after an upstream merge helps detect whether local self-evolution state was preserved or unexpectedly changed.
