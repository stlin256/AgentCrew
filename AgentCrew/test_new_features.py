#!/usr/bin/env python3
"""Manual smoke tests for AgentCrew optional features."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from connection_pool import Connection, ConnectionPool
from dependency_graph import DependencyGraph
from persistence import JSONFileBackend, SQLiteBackend, StateManager


def test_dependency_graph() -> bool:
    graph = DependencyGraph()
    tasks = ["init", "config", "setup-deps", "build", "test", "deploy"]
    for task_id in tasks:
        graph.add_node(task_id, {"description": task_id})

    dependencies = [
        ("config", "init"),
        ("setup-deps", "init"),
        ("build", "config"),
        ("build", "setup-deps"),
        ("test", "build"),
        ("deploy", "test"),
    ]
    for task_id, depends_on in dependencies:
        graph.add_dependency(task_id, depends_on)

    order = graph.get_topological_order()
    layers = graph.get_execution_layers()
    print(f"Topological order: {order}")
    print(f"Execution layers: {layers}")

    graph.update_status("init", "completed")
    graph.update_status("config", "completed")
    graph.update_status("setup-deps", "completed")
    graph.update_status("build", "running")

    graph2 = DependencyGraph.from_json(graph.to_json())
    return set(graph2.nodes.keys()) == set(tasks)


def test_connection_pool() -> bool:
    class MockConnection(Connection):
        def __init__(self, conn_id, pool):
            super().__init__(conn_id, pool)
            self._connected = True

        def ping(self):
            return self._connected

        def close(self):
            self._connected = False

    pool = ConnectionPool(
        name="test-pool",
        min_size=2,
        max_size=5,
        max_idle_time=60,
        factory=lambda: MockConnection(f"conn-{id(object())}", None),
    )

    pool.start_maintenance()
    try:
        with pool.get_connection() as conn:
            assert conn.ping()
        print(f"Connection pool stats: {pool.get_stats()}")
    finally:
        pool.stop_maintenance()
        pool.close_all()
    return True


def test_persistence() -> bool:
    data_dir = Path("./data")
    json_dir = data_dir / "test_json"
    sqlite_path = data_dir / "test_state.db"

    state_manager = StateManager(JSONFileBackend(str(json_dir)))
    state_manager.save_state(
        "executor/tasks",
        [
            {"id": "task-1", "title": "Task 1", "status": "completed"},
            {"id": "task-2", "title": "Task 2", "status": "pending"},
        ],
    )
    tasks = state_manager.load_state("executor/tasks")

    sqlite_manager = StateManager(SQLiteBackend(str(sqlite_path)))
    sqlite_manager.save_state("system/info", {"version": "1.0.0", "platform": sys.platform})
    info = sqlite_manager.load_state("system/info")

    shutil.rmtree(json_dir, ignore_errors=True)
    sqlite_path.unlink(missing_ok=True)
    return bool(tasks) and info["version"] == "1.0.0"


def main() -> int:
    checks = [
        ("dependency graph", test_dependency_graph),
        ("connection pool", test_connection_pool),
        ("persistence", test_persistence),
    ]
    results = []
    for name, check in checks:
        try:
            passed = check()
        except Exception as exc:
            print(f"{name}: failed ({exc})")
            passed = False
        else:
            print(f"{name}: {'passed' if passed else 'failed'}")
        results.append(passed)
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
