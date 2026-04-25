"""Command line interface for AgentCrew."""
from __future__ import annotations

import argparse
import json
from typing import Any, Iterable

from . import __version__
from .agents import load_teams
from .communication import MessageType, get_communication
from .config import load_config
from .executor import TaskStatus, get_executor
from .evolution import EvolutionPipeline, PromptAssembler
from .llm import create_llm_provider


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _add_json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON.")


def _format_rows(headers: Iterable[str], rows: Iterable[Iterable[Any]]) -> str:
    headers = list(headers)
    rows = [[str(value) for value in row] for row in rows]
    widths = [len(header) for header in headers]
    for row in rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(value))

    def render(row: Iterable[Any]) -> str:
        return "  ".join(str(value).ljust(widths[index]) for index, value in enumerate(row))

    output = [render(headers), render("-" * width for width in widths)]
    output.extend(render(row) for row in rows)
    return "\n".join(output)


def cmd_version(args: argparse.Namespace) -> int:
    if args.json:
        _print_json({"version": __version__})
    else:
        print(f"AgentCrew {__version__}")
    return 0


def cmd_teams(args: argparse.Namespace) -> int:
    teams = load_teams(args.config)
    payload = {team_id: team.get_status() for team_id, team in teams.items()}
    if args.json:
        _print_json(payload)
        return 0

    rows = [
        (team_id, status["name"], status["member_count"])
        for team_id, status in payload.items()
    ]
    print(_format_rows(("team_id", "name", "members"), rows))
    return 0


def cmd_task_create(args: argparse.Namespace) -> int:
    executor = get_executor()
    task = executor.create_task(
        title=args.title,
        description=args.description or "",
        task_type=args.type,
        parent_id=args.parent_id,
        metadata={"role_id": args.role_id, "memory_policy_id": args.memory_policy} if args.role_id or args.memory_policy else None,
    )
    if args.assignee:
        executor.assign_task(task.id, args.assignee)

    payload = task.to_dict()
    if args.json:
        _print_json(payload)
    else:
        print(f"Created task {task.id}: {task.title}")
    return 0


def cmd_task_list(args: argparse.Namespace) -> int:
    executor = get_executor()
    tasks = executor.get_all_tasks()
    if args.status:
        status = TaskStatus(args.status)
        tasks = [task.to_dict() for task in executor.get_tasks_by_status(status)]

    if args.json:
        _print_json(tasks)
        return 0

    if not tasks:
        print("No tasks found.")
        return 0

    rows = [
        (
            task["id"],
            task["status"],
            task.get("assignee") or "-",
            task["title"],
        )
        for task in tasks
    ]
    print(_format_rows(("id", "status", "assignee", "title"), rows))
    return 0


def cmd_task_show(args: argparse.Namespace) -> int:
    task = get_executor().get_task(args.task_id)
    if task is None:
        print(f"Task not found: {args.task_id}")
        return 1

    payload = task.to_dict()
    if args.json:
        _print_json(payload)
    else:
        print(f"{payload['id']} [{payload['status']}] {payload['title']}")
        if payload.get("description"):
            print(payload["description"])
    return 0


def cmd_task_run(args: argparse.Namespace) -> int:
    result = get_executor().execute_task(args.task_id)
    if args.json:
        _print_json(result)
    else:
        print(result.get("message") or result.get("status") or result)
    return 0 if result.get("status") != "error" else 1


def cmd_task_stats(args: argparse.Namespace) -> int:
    stats = get_executor().get_statistics()
    if args.json:
        _print_json(stats)
    else:
        for key, value in stats.items():
            print(f"{key}: {value}")
    return 0


def cmd_llm_config(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    payload = config.to_dict()
    if args.json:
        _print_json(payload)
    else:
        for key in sorted(payload):
            print(f"{key}: {payload[key]}")
    return 0


def cmd_llm_prompt(args: argparse.Namespace) -> int:
    provider = create_llm_provider(load_config(args.config))
    messages = []
    if args.system:
        messages.append({"role": "system", "content": args.system})
    messages.append({"role": "user", "content": args.prompt})
    response = provider.complete(messages)
    payload = response.to_dict()
    if args.json:
        _print_json(payload)
    else:
        print(response.content)
    return 0


def cmd_message_send(args: argparse.Namespace) -> int:
    msg_type = MessageType(args.type)
    message_id = get_communication().send_message(
        sender=args.sender,
        receiver=args.receiver,
        content=args.content,
        msg_type=msg_type,
    )
    if args.json:
        _print_json({"message_id": message_id})
    else:
        print(f"Sent message {message_id}")
    return 0


def cmd_message_inbox(args: argparse.Namespace) -> int:
    messages = get_communication().get_inbox(args.agent_id, unread_only=args.unread)
    payload = [message.to_dict() for message in messages]
    if args.json:
        _print_json(payload)
        return 0

    if not payload:
        print("No messages found.")
        return 0

    rows = [
        (
            message["id"],
            message["type"],
            message["sender"],
            "no" if message["read"] else "yes",
            message["content"],
        )
        for message in payload
    ]
    print(_format_rows(("id", "type", "sender", "unread", "content"), rows))
    return 0


def cmd_evolve_status(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.status(limit=args.limit)
    if args.json:
        _print_json(payload)
    else:
        git = payload["git"]
        ledger = payload["ledger"]
        print(f"Workspace: {payload['workspace']}")
        print(f"Branch: {git['branch']} @ {git['head']}")
        print(f"Clean: {git['clean']}")
        print(f"Ledger: {ledger['ledger_path']}")
        print(f"Recent events: {ledger['event_count']}")
        if ledger.get("latest_transaction_id"):
            print(f"Latest: {ledger['latest_transaction_id']} ({ledger['latest_status']})")
    return 0


def cmd_evolve_snapshot(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.evolution_snapshot()
    if args.json:
        _print_json(payload)
    else:
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Fingerprint: {payload['fingerprint']}")
        print(f"Protected paths: {len(payload['protected_paths'])}")
        for item in payload["path_states"]:
            print(f"- {item['path']} [{item['kind']}] {item['sha256'] or 'missing'}")
    return 0


def cmd_evolve_prompt_build(args: argparse.Namespace) -> int:
    assembler = PromptAssembler(base_dir=args.assets_dir)
    variables = {}
    for item in args.var or []:
        key, _, value = item.partition("=")
        if key:
            variables[key] = value
    payload = assembler.assemble_role_prompt(
        args.role_id,
        variables=variables,
        include_system=not args.no_system,
        memory_policy_id=args.memory_policy,
    )
    if args.json:
        _print_json(payload)
    else:
        print(payload["content"])
    return 0


def cmd_evolve_memory_update(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.update_memory_policy_asset(
        args.policy_id,
        retention_days=args.retention_days,
        summarize_after_messages=args.summarize_after_messages,
        importance_threshold=args.importance_threshold,
        rules=args.rule,
        rationale=args.rationale or "",
        proposal_id=args.proposal_id,
    )
    if args.json:
        _print_json(payload)
    else:
        policy = payload["memory_policy"]
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Memory policy: {policy['policy_id']} v{policy['version']}")
    return 0


def cmd_evolve_role_propose(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.propose_role_update(
        args.role_id,
        goal=args.goal,
        responsibilities=args.responsibility,
        capabilities=args.capability,
        constraints=args.constraint,
        rationale=args.rationale or "",
        risk=args.risk,
    )
    if args.json:
        _print_json(payload)
    else:
        proposal = payload["proposal"]
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Proposal: {proposal['proposal_id']}")
    return 0


def cmd_evolve_memory_propose(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.propose_memory_policy_update(
        args.policy_id,
        goal=args.goal,
        retention_days=args.retention_days,
        summarize_after_messages=args.summarize_after_messages,
        importance_threshold=args.importance_threshold,
        rules=args.rule,
        rationale=args.rationale or "",
        risk=args.risk,
    )
    if args.json:
        _print_json(payload)
    else:
        proposal = payload["proposal"]
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Proposal: {proposal['proposal_id']}")
    return 0


def cmd_evolve_recommend(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.recommend_next_actions(limit=args.limit)
    if args.json:
        _print_json(payload)
    else:
        print(f"Next action: {payload['next_action']}")
        for item in payload["recommendations"]:
            print(f"- [{item['priority']}] {item['action']}: {item['reason']}")
    return 0


def cmd_evolve_follow_up(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.create_followup_proposals(limit=args.limit, max_proposals=args.max_proposals)
    if args.json:
        _print_json(payload)
    else:
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Next action: {payload['next_action']}")
        print(f"Follow-up proposals: {payload['proposal_count']}")
        if payload.get("skipped_count"):
            print(f"Skipped duplicates: {payload['skipped_count']}")
        for proposal in payload["proposals"]:
            print(f"- {proposal['proposal_id']} [{proposal['target']['domain']}] {proposal['goal']}")
    return 0


def cmd_evolve_loop(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.run_autonomous_loop(
        limit=args.limit,
        validate=not args.no_validate,
        max_followups=args.max_followups,
    )
    if args.json:
        _print_json(payload)
    else:
        print(f"Transaction: {payload['transaction_id']}")
        print(payload["summary"])
        print(f"Validation: {'passed' if payload['validation'].get('passed') else 'blocked'}")
        print(f"Reports scored: {payload['scores']['report_count']}")
        print(f"Next action: {payload['recommendations']['next_action']}")
        print(f"Follow-up proposals: {payload['followup']['proposal_count']}")
    return 0 if payload["validation"].get("passed") else 1


def cmd_evolve_score(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.score_reports(limit=args.limit)
    if args.json:
        _print_json(payload)
    else:
        print(f"Reports scored: {payload['report_count']}")
        print(f"Average score: {payload['average_score']:.1f}")
        for score in payload["scores"]:
            print(f"- {score['report_id']} score={score['score']} recommendation={score['recommendation']}")
    return 0


def cmd_evolve_reports(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.report_store.summarize(limit=args.limit)
    if args.json:
        _print_json(payload)
    else:
        print(f"Reports: {payload['report_count']} ({payload['report_path']})")
        for report in payload["reports"]:
            print(f"- {report['report_id']} [{report['status']}] {report['summary']}")
    return 0


def cmd_evolve_prompt_propose(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    template = args.template
    if args.template_file:
        template = open(args.template_file, "r", encoding="utf-8").read()
    payload = pipeline.propose_prompt_update(
        args.prompt_id,
        template,
        goal=args.goal,
        rationale=args.rationale or "",
        risk=args.risk,
    )
    if args.json:
        _print_json(payload)
    else:
        proposal = payload["proposal"]
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Proposal: {proposal['proposal_id']}")
        print(f"Status: {proposal['status']}")
    return 0


def cmd_evolve_llm_prompt_propose(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.propose_prompt_update_with_llm(
        args.prompt_id,
        goal=args.goal,
        instructions=args.instructions or "",
        rationale=args.rationale or "",
        risk=args.risk,
    )
    if args.json:
        _print_json(payload)
    else:
        proposal = payload["proposal"]
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Proposal: {proposal['proposal_id']}")
        print(f"LLM: {proposal['metadata'].get('llm_provider')} / {proposal['metadata'].get('llm_model')}")
    return 0


def cmd_evolve_apply(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.apply_proposal(args.proposal_id, validate=not args.no_validate)
    if args.json:
        _print_json(payload)
    else:
        print(f"Transaction: {payload['transaction_id']}")
        if "prompt" in payload:
            print(f"Applied prompt: {payload['prompt']['prompt_id']} v{payload['prompt']['version']}")
        else:
            print(f"Status: {payload.get('status', 'applied')}")
    return 0 if payload.get("status") != "blocked" else 1


def cmd_evolve_prompt_update(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    template = args.template
    if args.template_file:
        template = open(args.template_file, "r", encoding="utf-8").read()
    payload = pipeline.update_prompt_asset(
        args.prompt_id,
        template,
        rationale=args.rationale or "",
        proposal_id=args.proposal_id,
    )
    if args.json:
        _print_json(payload)
    else:
        prompt = payload["prompt"]
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Prompt: {prompt['prompt_id']} v{prompt['version']}")
    return 0


def cmd_evolve_role_update(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.update_role_asset(
        args.role_id,
        responsibilities=args.responsibility,
        capabilities=args.capability,
        constraints=args.constraint,
        rationale=args.rationale or "",
        proposal_id=args.proposal_id,
    )
    if args.json:
        _print_json(payload)
    else:
        role = payload["role"]
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Role: {role['role_id']} v{role['version']}")
    return 0


def cmd_evolve_proposals(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.proposals_summary()
    if args.json:
        _print_json(payload)
    else:
        print(f"Proposals: {payload['proposal_count']} ({payload['proposal_path']})")
        for proposal in payload["proposals"]:
            target = proposal["target"]
            print(f"- {proposal['proposal_id']} [{proposal['status']}] {target['domain']}:{target['name']} - {proposal['goal']}")
    return 0


def cmd_evolve_proposal_status(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.set_proposal_status(args.proposal_id, args.status, reason=args.reason or "")
    if args.json:
        _print_json(payload)
    else:
        proposal = payload["proposal"]
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Proposal: {proposal['proposal_id']}")
        print(f"Status: {proposal['status']}")
    return 0


def cmd_evolve_assets(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.seed_assets(overwrite=args.overwrite) if args.seed else pipeline.assets_summary()
    if args.json:
        _print_json(payload)
    else:
        if args.seed:
            print(f"Transaction: {payload['transaction_id']}")
            print(f"Seeded prompts: {payload['prompt_count']}")
            print(f"Seeded roles: {payload['role_count']}")
        else:
            print(f"Prompts: {payload['prompts']['prompt_count']} ({payload['prompts']['prompt_path']})")
            print(f"Roles: {payload['roles']['role_count']} ({payload['roles']['role_path']})")
    return 0


def cmd_evolve_plan(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.plan_system_evolution(
        goal=args.goal,
        domains=args.domain,
        risk=args.risk,
    )
    if args.json:
        _print_json(payload)
    else:
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Goal: {payload['goal']}")
        print(f"Proposals: {payload['proposal_count']}")
        for proposal in payload["proposals"]:
            target = proposal["target"]
            print(f"- {target['domain']}: {target['name']} [{proposal['risk']}]")
    return 0


def cmd_evolve_run(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.run_validation_cycle(dry_run=not args.apply)
    if args.json:
        _print_json(payload)
    else:
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Passed: {payload.get('passed', False)}")
        if payload.get("error"):
            print(f"Error: {payload['error']}")
    return 0 if payload.get("passed") else 1


def cmd_upstream_plan(args: argparse.Namespace) -> int:
    pipeline = EvolutionPipeline(args.workspace)
    payload = pipeline.upstream_plan(remote=args.remote)
    if args.json:
        _print_json(payload)
    else:
        print(f"Transaction: {payload['transaction_id']}")
        print(f"Remote: {payload['remote']}")
        print(f"Current: {payload['current_branch']} @ {payload['current_head']}")
        print(f"Suggested branch: {payload['suggested_branch']}")
        print(f"Worktree: {payload['worktree_path']}")
        print("Fetch command: " + " ".join(payload["fetch_command"]))
        print("Protected paths:")
        for protected_path in payload["protected_paths"]:
            print(f"- {protected_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="AgentCrew",
        description="Manage AgentCrew teams, tasks, and messages.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    version_parser = subcommands.add_parser("version", help="Show AgentCrew version.")
    _add_json_flag(version_parser)
    version_parser.set_defaults(func=cmd_version)

    teams_parser = subcommands.add_parser("teams", help="List configured teams.")
    teams_parser.add_argument("--config", default="data/agent_teams.json", help="Team config JSON path.")
    _add_json_flag(teams_parser)
    teams_parser.set_defaults(func=cmd_teams)

    task_parser = subcommands.add_parser("task", help="Manage tasks.")
    task_subcommands = task_parser.add_subparsers(dest="task_command", required=True)

    create_parser = task_subcommands.add_parser("create", help="Create a task.")
    create_parser.add_argument("title", help="Task title.")
    create_parser.add_argument("--description", "-d", default="", help="Task description.")
    create_parser.add_argument("--type", default="default", help="Task type used to select a handler.")
    create_parser.add_argument("--assignee", help="Agent or worker assigned to the task.")
    create_parser.add_argument("--parent-id", help="Parent task id.")
    create_parser.add_argument("--role-id", help="Runtime role id for evolved prompt context.")
    create_parser.add_argument("--memory-policy", help="Memory policy id for evolved prompt context.")
    _add_json_flag(create_parser)
    create_parser.set_defaults(func=cmd_task_create)

    list_parser = task_subcommands.add_parser("list", help="List tasks in the current process.")
    list_parser.add_argument("--status", choices=[status.value for status in TaskStatus], help="Filter by task status.")
    _add_json_flag(list_parser)
    list_parser.set_defaults(func=cmd_task_list)

    show_parser = task_subcommands.add_parser("show", help="Show task details.")
    show_parser.add_argument("task_id", help="Task id.")
    _add_json_flag(show_parser)
    show_parser.set_defaults(func=cmd_task_show)

    run_parser = task_subcommands.add_parser("run", help="Execute a task by id.")
    run_parser.add_argument("task_id", help="Task id.")
    _add_json_flag(run_parser)
    run_parser.set_defaults(func=cmd_task_run)

    stats_parser = task_subcommands.add_parser("stats", help="Show task statistics.")
    _add_json_flag(stats_parser)
    stats_parser.set_defaults(func=cmd_task_stats)

    llm_parser = subcommands.add_parser("llm", help="Use configured LLM providers.")
    llm_subcommands = llm_parser.add_subparsers(dest="llm_command", required=True)

    llm_config_parser = llm_subcommands.add_parser("config", help="Show resolved LLM/runtime configuration.")
    llm_config_parser.add_argument("--config", help="Config file path.")
    _add_json_flag(llm_config_parser)
    llm_config_parser.set_defaults(func=cmd_llm_config)

    llm_prompt_parser = llm_subcommands.add_parser("prompt", help="Send a prompt to the configured LLM provider.")
    llm_prompt_parser.add_argument("prompt", help="User prompt.")
    llm_prompt_parser.add_argument("--system", help="Optional system prompt.")
    llm_prompt_parser.add_argument("--config", help="Config file path.")
    _add_json_flag(llm_prompt_parser)
    llm_prompt_parser.set_defaults(func=cmd_llm_prompt)

    message_parser = subcommands.add_parser("message", help="Send and read messages.")
    message_subcommands = message_parser.add_subparsers(dest="message_command", required=True)

    send_parser = message_subcommands.add_parser("send", help="Send a message.")
    send_parser.add_argument("sender", help="Sender id.")
    send_parser.add_argument("receiver", help="Receiver id.")
    send_parser.add_argument("content", help="Message content.")
    send_parser.add_argument("--type", choices=[msg_type.value for msg_type in MessageType], default=MessageType.CHAT.value)
    _add_json_flag(send_parser)
    send_parser.set_defaults(func=cmd_message_send)

    inbox_parser = message_subcommands.add_parser("inbox", help="Show an agent inbox.")
    inbox_parser.add_argument("agent_id", help="Agent id.")
    inbox_parser.add_argument("--unread", action="store_true", help="Only show unread messages.")
    _add_json_flag(inbox_parser)
    inbox_parser.set_defaults(func=cmd_message_inbox)


    evolve_parser = subcommands.add_parser("evolve", help="Run self-evolution safety workflows.")
    evolve_subcommands = evolve_parser.add_subparsers(dest="evolve_command", required=True)

    evolve_status_parser = evolve_subcommands.add_parser("status", help="Show evolution ledger and git status.")
    evolve_status_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_status_parser.add_argument("--limit", type=int, default=20, help="Number of recent ledger events to show.")
    _add_json_flag(evolve_status_parser)
    evolve_status_parser.set_defaults(func=cmd_evolve_status)

    evolve_snapshot_parser = evolve_subcommands.add_parser(
        "snapshot",
        help="Record a fingerprinted snapshot of protected self-evolution state.",
    )
    evolve_snapshot_parser.add_argument("--workspace", default=".", help="Workspace root.")
    _add_json_flag(evolve_snapshot_parser)
    evolve_snapshot_parser.set_defaults(func=cmd_evolve_snapshot)







    evolve_prompt_build_parser = evolve_subcommands.add_parser("prompt-build", help="Assemble a runtime role prompt from versioned assets.")
    evolve_prompt_build_parser.add_argument("role_id", help="Role id, e.g. developer or qa.")
    evolve_prompt_build_parser.add_argument("--assets-dir", default="data/evolution", help="Directory containing prompts/roles/memory policy JSON assets.")
    evolve_prompt_build_parser.add_argument("--memory-policy", default="memory.default", help="Memory policy id to include.")
    evolve_prompt_build_parser.add_argument("--no-system", action="store_true", help="Omit the system prompt section.")
    evolve_prompt_build_parser.add_argument("--var", action="append", help="Template variable in key=value form. Repeat for multiple values.")
    _add_json_flag(evolve_prompt_build_parser)
    evolve_prompt_build_parser.set_defaults(func=cmd_evolve_prompt_build)






    evolve_recommend_parser = evolve_subcommands.add_parser("recommend", help="Recommend next actions from evolution scores.")
    evolve_recommend_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_recommend_parser.add_argument("--limit", type=int, default=20, help="Number of recent reports to analyze.")
    _add_json_flag(evolve_recommend_parser)
    evolve_recommend_parser.set_defaults(func=cmd_evolve_recommend)

    evolve_follow_up_parser = evolve_subcommands.add_parser(
        "follow-up",
        help="Create follow-up proposals from evolution recommendations.",
    )
    evolve_follow_up_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_follow_up_parser.add_argument("--limit", type=int, default=20, help="Number of recent reports to analyze.")
    evolve_follow_up_parser.add_argument("--max-proposals", type=int, help="Maximum follow-up proposals to create.")
    _add_json_flag(evolve_follow_up_parser)
    evolve_follow_up_parser.set_defaults(func=cmd_evolve_follow_up)

    evolve_loop_parser = evolve_subcommands.add_parser(
        "loop",
        help="Run one safe autonomous observe-score-recommend-propose loop.",
    )
    evolve_loop_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_loop_parser.add_argument("--limit", type=int, default=20, help="Number of recent apply reports to analyze.")
    evolve_loop_parser.add_argument("--max-followups", type=int, help="Maximum follow-up proposals to create.")
    evolve_loop_parser.add_argument("--no-validate", action="store_true", help="Skip pre-loop validation gate.")
    _add_json_flag(evolve_loop_parser)
    evolve_loop_parser.set_defaults(func=cmd_evolve_loop)

    evolve_score_parser = evolve_subcommands.add_parser("score", help="Score recent self-evolution reports.")
    evolve_score_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_score_parser.add_argument("--limit", type=int, default=20, help="Number of recent reports to score.")
    _add_json_flag(evolve_score_parser)
    evolve_score_parser.set_defaults(func=cmd_evolve_score)

    evolve_reports_parser = evolve_subcommands.add_parser("reports", help="List self-evolution outcome reports.")
    evolve_reports_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_reports_parser.add_argument("--limit", type=int, default=20, help="Number of recent reports to show.")
    _add_json_flag(evolve_reports_parser)
    evolve_reports_parser.set_defaults(func=cmd_evolve_reports)

    evolve_role_propose_parser = evolve_subcommands.add_parser("role-propose", help="Create an applicable role update proposal.")
    evolve_role_propose_parser.add_argument("role_id", help="Role id, e.g. developer.")
    evolve_role_propose_parser.add_argument("--goal", required=True, help="Proposal goal.")
    evolve_role_propose_parser.add_argument("--responsibility", action="append", help="Replacement responsibility. Repeat for multiple values.")
    evolve_role_propose_parser.add_argument("--capability", action="append", help="Replacement capability. Repeat for multiple values.")
    evolve_role_propose_parser.add_argument("--constraint", action="append", help="Replacement constraint. Repeat for multiple values.")
    evolve_role_propose_parser.add_argument("--rationale", default="", help="Proposal rationale.")
    evolve_role_propose_parser.add_argument("--risk", choices=["low", "medium", "high"], default="medium", help="Expected risk level.")
    evolve_role_propose_parser.add_argument("--workspace", default=".", help="Workspace root.")
    _add_json_flag(evolve_role_propose_parser)
    evolve_role_propose_parser.set_defaults(func=cmd_evolve_role_propose)

    evolve_memory_propose_parser = evolve_subcommands.add_parser("memory-propose", help="Create an applicable memory policy update proposal.")
    evolve_memory_propose_parser.add_argument("policy_id", help="Memory policy id, e.g. memory.default.")
    evolve_memory_propose_parser.add_argument("--goal", required=True, help="Proposal goal.")
    evolve_memory_propose_parser.add_argument("--retention-days", type=int, help="Retention window in days.")
    evolve_memory_propose_parser.add_argument("--summarize-after-messages", type=int, help="Summarize after this many messages.")
    evolve_memory_propose_parser.add_argument("--importance-threshold", type=int, help="Minimum importance score to retain.")
    evolve_memory_propose_parser.add_argument("--rule", action="append", help="Replacement memory rule. Repeat for multiple values.")
    evolve_memory_propose_parser.add_argument("--rationale", default="", help="Proposal rationale.")
    evolve_memory_propose_parser.add_argument("--risk", choices=["low", "medium", "high"], default="medium", help="Expected risk level.")
    evolve_memory_propose_parser.add_argument("--workspace", default=".", help="Workspace root.")
    _add_json_flag(evolve_memory_propose_parser)
    evolve_memory_propose_parser.set_defaults(func=cmd_evolve_memory_propose)

    evolve_prompt_propose_parser = evolve_subcommands.add_parser("prompt-propose", help="Create an applicable prompt update proposal.")
    evolve_prompt_propose_parser.add_argument("prompt_id", help="Prompt id, e.g. role.developer.")
    evolve_prompt_propose_parser.add_argument("--template", default="", help="Proposed prompt template text.")
    evolve_prompt_propose_parser.add_argument("--template-file", help="Read proposed prompt template from a UTF-8 file.")
    evolve_prompt_propose_parser.add_argument("--goal", required=True, help="Proposal goal.")
    evolve_prompt_propose_parser.add_argument("--rationale", default="", help="Proposal rationale.")
    evolve_prompt_propose_parser.add_argument("--risk", choices=["low", "medium", "high"], default="medium", help="Expected risk level.")
    evolve_prompt_propose_parser.add_argument("--workspace", default=".", help="Workspace root.")
    _add_json_flag(evolve_prompt_propose_parser)
    evolve_prompt_propose_parser.set_defaults(func=cmd_evolve_prompt_propose)

    evolve_llm_prompt_propose_parser = evolve_subcommands.add_parser(
        "llm-prompt-propose",
        help="Use the configured LLM to draft an applicable prompt update proposal.",
    )
    evolve_llm_prompt_propose_parser.add_argument("prompt_id", help="Prompt id, e.g. role.developer.")
    evolve_llm_prompt_propose_parser.add_argument("--goal", required=True, help="Proposal goal.")
    evolve_llm_prompt_propose_parser.add_argument("--instructions", default="", help="Additional drafting instructions for the LLM.")
    evolve_llm_prompt_propose_parser.add_argument("--rationale", default="", help="Proposal rationale.")
    evolve_llm_prompt_propose_parser.add_argument("--risk", choices=["low", "medium", "high"], default="medium", help="Expected risk level.")
    evolve_llm_prompt_propose_parser.add_argument("--workspace", default=".", help="Workspace root.")
    _add_json_flag(evolve_llm_prompt_propose_parser)
    evolve_llm_prompt_propose_parser.set_defaults(func=cmd_evolve_llm_prompt_propose)

    evolve_apply_parser = evolve_subcommands.add_parser("apply", help="Apply an approved proposal with a registered applicator.")
    evolve_apply_parser.add_argument("proposal_id", help="Approved proposal id.")
    evolve_apply_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_apply_parser.add_argument("--no-validate", action="store_true", help="Skip validation gate after applying the proposal.")
    _add_json_flag(evolve_apply_parser)
    evolve_apply_parser.set_defaults(func=cmd_evolve_apply)

    evolve_memory_update_parser = evolve_subcommands.add_parser("memory-update", help="Update a versioned memory policy asset.")
    evolve_memory_update_parser.add_argument("policy_id", help="Memory policy id, e.g. memory.default.")
    evolve_memory_update_parser.add_argument("--retention-days", type=int, help="Retention window in days.")
    evolve_memory_update_parser.add_argument("--summarize-after-messages", type=int, help="Summarize after this many messages.")
    evolve_memory_update_parser.add_argument("--importance-threshold", type=int, help="Minimum importance score to retain.")
    evolve_memory_update_parser.add_argument("--rule", action="append", help="Replacement memory rule. Repeat for multiple values.")
    evolve_memory_update_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_memory_update_parser.add_argument("--proposal-id", help="Approved proposal id tied to this update.")
    evolve_memory_update_parser.add_argument("--rationale", default="", help="Why this memory policy evolved.")
    _add_json_flag(evolve_memory_update_parser)
    evolve_memory_update_parser.set_defaults(func=cmd_evolve_memory_update)

    evolve_prompt_update_parser = evolve_subcommands.add_parser("prompt-update", help="Update a versioned prompt asset.")
    evolve_prompt_update_parser.add_argument("prompt_id", help="Prompt id, e.g. system.agentcrew or role.developer.")
    evolve_prompt_update_parser.add_argument("--template", default="", help="New prompt template text.")
    evolve_prompt_update_parser.add_argument("--template-file", help="Read new prompt template from a UTF-8 file.")
    evolve_prompt_update_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_prompt_update_parser.add_argument("--proposal-id", help="Approved proposal id tied to this update.")
    evolve_prompt_update_parser.add_argument("--rationale", default="", help="Why this prompt evolved.")
    _add_json_flag(evolve_prompt_update_parser)
    evolve_prompt_update_parser.set_defaults(func=cmd_evolve_prompt_update)

    evolve_role_update_parser = evolve_subcommands.add_parser("role-update", help="Update a versioned role asset.")
    evolve_role_update_parser.add_argument("role_id", help="Role id, e.g. developer or qa.")
    evolve_role_update_parser.add_argument("--responsibility", action="append", help="Replacement responsibility. Repeat for multiple values.")
    evolve_role_update_parser.add_argument("--capability", action="append", help="Replacement capability. Repeat for multiple values.")
    evolve_role_update_parser.add_argument("--constraint", action="append", help="Replacement constraint. Repeat for multiple values.")
    evolve_role_update_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_role_update_parser.add_argument("--proposal-id", help="Approved proposal id tied to this update.")
    evolve_role_update_parser.add_argument("--rationale", default="", help="Why this role evolved.")
    _add_json_flag(evolve_role_update_parser)
    evolve_role_update_parser.set_defaults(func=cmd_evolve_role_update)

    evolve_proposals_parser = evolve_subcommands.add_parser("proposals", help="List stored self-evolution proposals.")
    evolve_proposals_parser.add_argument("--workspace", default=".", help="Workspace root.")
    _add_json_flag(evolve_proposals_parser)
    evolve_proposals_parser.set_defaults(func=cmd_evolve_proposals)

    evolve_approve_parser = evolve_subcommands.add_parser("approve", help="Approve a proposal for future application.")
    evolve_approve_parser.add_argument("proposal_id", help="Proposal id.")
    evolve_approve_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_approve_parser.add_argument("--reason", default="", help="Approval rationale.")
    _add_json_flag(evolve_approve_parser)
    evolve_approve_parser.set_defaults(func=cmd_evolve_proposal_status, status="approved")

    evolve_reject_parser = evolve_subcommands.add_parser("reject", help="Reject a proposal.")
    evolve_reject_parser.add_argument("proposal_id", help="Proposal id.")
    evolve_reject_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_reject_parser.add_argument("--reason", default="", help="Rejection rationale.")
    _add_json_flag(evolve_reject_parser)
    evolve_reject_parser.set_defaults(func=cmd_evolve_proposal_status, status="rejected")

    evolve_assets_parser = evolve_subcommands.add_parser("assets", help="Inspect or seed versioned role and prompt assets.")
    evolve_assets_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_assets_parser.add_argument("--seed", action="store_true", help="Write baseline role and prompt assets if missing.")
    evolve_assets_parser.add_argument("--overwrite", action="store_true", help="Overwrite existing role and prompt assets when seeding.")
    _add_json_flag(evolve_assets_parser)
    evolve_assets_parser.set_defaults(func=cmd_evolve_assets)

    evolve_plan_parser = evolve_subcommands.add_parser("plan", help="Create non-mutating proposals for system self-evolution.")
    evolve_plan_parser.add_argument("goal", help="Evolution goal to plan for.")
    evolve_plan_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_plan_parser.add_argument(
        "--domain",
        action="append",
        choices=["roles", "prompts", "memory", "architecture", "code"],
        help="Limit planning to one domain. Repeat for multiple domains.",
    )
    evolve_plan_parser.add_argument("--risk", choices=["low", "medium", "high"], default="medium", help="Expected risk level.")
    _add_json_flag(evolve_plan_parser)
    evolve_plan_parser.set_defaults(func=cmd_evolve_plan)

    evolve_run_parser = evolve_subcommands.add_parser("run", help="Run a validation-only evolution cycle.")
    evolve_run_parser.add_argument("--workspace", default=".", help="Workspace root.")
    evolve_run_parser.add_argument("--apply", action="store_true", help="Reserved for future mutation mode; currently blocked safely.")
    _add_json_flag(evolve_run_parser)
    evolve_run_parser.set_defaults(func=cmd_evolve_run)

    upstream_parser = subcommands.add_parser("upstream", help="Plan safe upstream synchronization.")
    upstream_subcommands = upstream_parser.add_subparsers(dest="upstream_command", required=True)

    upstream_plan_parser = upstream_subcommands.add_parser("plan", help="Create a non-mutating upstream sync plan.")
    upstream_plan_parser.add_argument("--workspace", default=".", help="Workspace root.")
    upstream_plan_parser.add_argument("--remote", default="origin", help="Upstream remote name.")
    _add_json_flag(upstream_plan_parser)
    upstream_plan_parser.set_defaults(func=cmd_upstream_plan)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
