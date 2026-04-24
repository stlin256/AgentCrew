"""Demo for AgentCrew cleanup and memory modules."""
from __future__ import annotations

from pathlib import Path

try:
    from .cleanup import AutoCleaner, CleanupPolicy, CleanupScheduler
    from .memory import get_memory_manager
except ImportError:  # Allows `python AgentCrew/demo_cleanup_memory.py`.
    from cleanup import AutoCleaner, CleanupPolicy, CleanupScheduler
    from memory import get_memory_manager


DATA_DIR = Path("./data")


def demo_cleanup(data_dir: Path = DATA_DIR):
    """Run a dry-run cleanup and return the cleaner plus scheduler."""
    cleaner = AutoCleaner(data_dir=str(data_dir))

    try:
        from .cleanup.task_cleaner import TaskCleaner
    except ImportError:
        from cleanup.task_cleaner import TaskCleaner

    try:
        task_cleaner = TaskCleaner(str(data_dir))
        stats = task_cleaner.get_task_stats()
        print(f"Task cleanup stats: {stats}")
    except Exception as exc:
        print(f"Task stats are unavailable: {exc}")

    results = cleaner.clean_all(
        policy=CleanupPolicy.DRY_RUN,
        max_age_days=30,
        archive=True,
    )
    print(f"Dry-run cleanup results: {results}")

    scheduler = CleanupScheduler(data_dir=str(data_dir))
    scheduler.set_schedule(interval="daily", hour=3)
    scheduler.set_cleanup_config(
        max_age_days=30,
        archive=True,
        archive_dir=str(data_dir / "archives"),
    )
    return cleaner, scheduler


def demo_memory(data_dir: Path = DATA_DIR):
    """Store and recall sample memories."""
    memory = get_memory_manager(data_dir=str(data_dir), vector_backend="memory")

    memory.remember(
        content="AgentCrew is a multi-agent collaboration framework.",
        memory_type="knowledge",
        importance=8,
    )
    memory.remember(
        content="The user prefers concise technical explanations.",
        memory_type="preference",
        importance=7,
    )

    memory.add_message("user", "Please introduce AgentCrew.")
    memory.add_message("assistant", "AgentCrew coordinates teams, tasks, and messages.")

    results = memory.recall("agent framework")
    print(f"Recalled {len(results)} memories")

    context = memory.get_context(query="agent capabilities", include_long_term=True)
    print(f"Context keys: {list(context.keys()) if isinstance(context, dict) else type(context)}")

    stats = memory.get_stats()
    print(f"Memory stats: {stats}")
    return memory


def main() -> None:
    demo_cleanup()
    demo_memory()


if __name__ == "__main__":
    main()
