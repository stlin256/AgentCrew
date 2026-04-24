"""SQLite call logging utilities for AgentCrew."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


class CallStatus(Enum):
    """Call lifecycle status."""

    SUCCESS = "success"
    FAILED = "failed"
    PENDING = "pending"
    RUNNING = "running"


def get_default_call_log_db() -> Path:
    """Return a platform-safe default SQLite database path for call logs."""
    env_path = os.getenv("AGENTCREW_CALL_LOG_DB")
    if env_path:
        return Path(env_path).expanduser()

    if os.name == "nt":
        base_dir = os.getenv("LOCALAPPDATA") or os.getenv("APPDATA")
        if base_dir:
            return Path(base_dir) / "AgentCrew" / "call_logs" / "calls.db"

    xdg_state_home = os.getenv("XDG_STATE_HOME")
    if xdg_state_home:
        return Path(xdg_state_home).expanduser() / "agentcrew" / "call_logs" / "calls.db"

    return Path.home() / ".local" / "state" / "agentcrew" / "call_logs" / "calls.db"


class CallLogger:
    """Call logger backed by SQLite."""

    _instance = None
    _lock = threading.RLock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, db_path: str | Path | None = None):
        if hasattr(self, "_initialized"):
            return
        self._initialized = True
        self.db_path = Path(db_path).expanduser() if db_path else get_default_call_log_db()
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        except FileExistsError:
            fallback = Path.cwd() / "data" / "call_logs" / "calls.db"
            fallback.parent.mkdir(parents=True, exist_ok=True)
            self.db_path = fallback
        self._callbacks: List[Callable] = []
        self._init_db()

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS calls (
                    call_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    source TEXT NOT NULL,
                    action TEXT NOT NULL,
                    params TEXT,
                    result TEXT,
                    status TEXT NOT NULL,
                    duration_ms REAL,
                    summary TEXT,
                    metadata TEXT,
                    tokens_used INTEGER DEFAULT 0,
                    tokens_prompt INTEGER DEFAULT 0,
                    tokens_completion INTEGER DEFAULT 0,
                    cost_usd REAL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_calls_timestamp
                ON calls(timestamp)
                """
            )
            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_calls_source
                ON calls(source)
                """
            )
            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_calls_status
                ON calls(status)
                """
            )

    def _get_connection(self):
        return sqlite3.connect(str(self.db_path))

    def register_callback(self, callback: Callable) -> None:
        self._callbacks.append(callback)

    def log_call(
        self,
        source: str,
        action: str,
        params: Optional[Dict[str, Any]] = None,
        result: Optional[Dict[str, Any]] = None,
        status: CallStatus = CallStatus.SUCCESS,
        duration_ms: float = 0,
        metadata: Optional[Dict[str, Any]] = None,
        call_id: Optional[str] = None,
        tokens_used: int | None = None,
        tokens_prompt: int | None = None,
        tokens_completion: int | None = None,
        cost_usd: float | None = None,
    ) -> str:
        call_id = call_id or f"call-{uuid.uuid4().hex[:12]}"
        timestamp = datetime.now().isoformat()
        truncated_params = self._truncate_data(params) if params else {}
        truncated_result = self._truncate_data(result) if result else {}
        summary = self._generate_summary(action, truncated_result, status)

        if tokens_used is None:
            tokens_used = int(duration_ms * 10) if duration_ms else 0
        if tokens_prompt is None:
            tokens_prompt = tokens_used // 2
        if tokens_completion is None:
            tokens_completion = tokens_used - tokens_prompt
        if cost_usd is None:
            cost_usd = tokens_used / 1_000_000 * 0.01 if tokens_used else 0

        record = {
            "call_id": call_id,
            "timestamp": timestamp,
            "source": source,
            "action": action,
            "params": truncated_params,
            "result": truncated_result,
            "status": status.value,
            "duration_ms": duration_ms,
            "summary": summary,
            "metadata": metadata or {},
            "tokens_used": tokens_used,
            "tokens_prompt": tokens_prompt,
            "tokens_completion": tokens_completion,
            "cost_usd": cost_usd,
        }
        self._write_record(record)

        for callback in self._callbacks:
            try:
                callback(record)
            except Exception as exc:
                print(f"Call logger callback failed: {exc}")

        return call_id

    def _truncate_data(self, data: Any, max_size: int = 1000) -> Any:
        if isinstance(data, dict):
            return {key: self._truncate_data(value, max_size) for key, value in data.items()}
        if isinstance(data, list):
            return data[:10]
        if isinstance(data, str):
            return data[:max_size]
        return data

    def _generate_summary(self, action: str, result: Dict, status: CallStatus) -> str:
        if status == CallStatus.SUCCESS:
            return f"{action} completed"
        if status == CallStatus.FAILED:
            return f"{action} failed"
        if status == CallStatus.RUNNING:
            return f"{action} running"
        return action

    def _write_record(self, record: Dict[str, Any]) -> None:
        try:
            with self._get_connection() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO calls
                    (call_id, timestamp, source, action, params, result, status,
                     duration_ms, summary, metadata, tokens_used, tokens_prompt,
                     tokens_completion, cost_usd, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                    """,
                    (
                        record["call_id"],
                        record["timestamp"],
                        record["source"],
                        record["action"],
                        json.dumps(record.get("params", {}), ensure_ascii=False),
                        json.dumps(record.get("result", {}), ensure_ascii=False),
                        record["status"],
                        record.get("duration_ms", 0),
                        record.get("summary", ""),
                        json.dumps(record.get("metadata", {}), ensure_ascii=False),
                        record.get("tokens_used", 0),
                        record.get("tokens_prompt", 0),
                        record.get("tokens_completion", 0),
                        record.get("cost_usd", 0),
                    ),
                )
        except Exception as exc:
            print(f"Failed to write call log: {exc}")

    def log_call_start(
        self,
        source: str,
        action: str,
        params: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        return self.log_call(
            source=source,
            action=action,
            params=params,
            status=CallStatus.RUNNING,
            metadata=metadata,
        )

    def log_call_end(
        self,
        call_id: str,
        result: Optional[Dict[str, Any]] = None,
        status: CallStatus = CallStatus.SUCCESS,
        duration_ms: float = 0,
        metadata: Optional[Dict[str, Any]] = None,
        tokens_used: int | None = None,
        tokens_prompt: int | None = None,
        tokens_completion: int | None = None,
        cost_usd: float | None = None,
    ) -> None:
        if tokens_used is None:
            tokens_used = int(duration_ms * 10) if duration_ms else 0
        if tokens_prompt is None:
            tokens_prompt = tokens_used // 2
        if tokens_completion is None:
            tokens_completion = tokens_used - tokens_prompt
        if cost_usd is None:
            cost_usd = tokens_used / 1_000_000 * 0.01 if tokens_used else 0

        truncated_result = self._truncate_data(result) if result else {}
        summary = self._generate_summary("", truncated_result, status)
        try:
            with self._get_connection() as conn:
                conn.execute(
                    """
                    UPDATE calls
                    SET result = ?, status = ?, duration_ms = ?, summary = ?,
                        metadata = ?, tokens_used = ?, tokens_prompt = ?,
                        tokens_completion = ?, cost_usd = ?
                    WHERE call_id = ?
                    """,
                    (
                        json.dumps(truncated_result, ensure_ascii=False),
                        status.value,
                        duration_ms,
                        summary,
                        json.dumps(metadata or {}, ensure_ascii=False),
                        tokens_used,
                        tokens_prompt,
                        tokens_completion,
                        cost_usd or 0,
                        call_id,
                    ),
                )
        except Exception as exc:
            print(f"Failed to update call log: {exc}")

    def get_calls(
        self,
        source: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if source:
                cursor.execute(
                    """
                    SELECT call_id, timestamp, source, action, params, result, status,
                           duration_ms, summary, metadata, tokens_used, tokens_prompt,
                           tokens_completion, cost_usd
                    FROM calls
                    WHERE source = ?
                    ORDER BY timestamp DESC
                    LIMIT ? OFFSET ?
                    """,
                    (source, limit, offset),
                )
            else:
                cursor.execute(
                    """
                    SELECT call_id, timestamp, source, action, params, result, status,
                           duration_ms, summary, metadata, tokens_used, tokens_prompt,
                           tokens_completion, cost_usd
                    FROM calls
                    ORDER BY timestamp DESC
                    LIMIT ? OFFSET ?
                    """,
                    (limit, offset),
                )
            rows = cursor.fetchall()

        calls = []
        for row in rows:
            calls.append(
                {
                    "call_id": row[0],
                    "timestamp": row[1],
                    "source": row[2],
                    "action": row[3],
                    "params": json.loads(row[4]) if row[4] else {},
                    "result": json.loads(row[5]) if row[5] else {},
                    "status": row[6],
                    "duration_ms": row[7],
                    "summary": row[8],
                    "metadata": json.loads(row[9]) if row[9] else {},
                    "tokens_used": row[10],
                    "tokens_prompt": row[11],
                    "tokens_completion": row[12],
                    "cost_usd": row[13],
                }
            )
        return calls

    def get_stats(self, days: int = 7) -> Dict[str, Any]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    COUNT(*) as total_calls,
                    SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as success_calls,
                    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed_calls,
                    AVG(duration_ms) as avg_duration_ms,
                    SUM(tokens_used) as total_tokens,
                    SUM(cost_usd) as total_cost
                FROM calls
                WHERE datetime(timestamp) >= datetime('now', ?)
                """,
                (f"-{days} days",),
            )
            row = cursor.fetchone()

        total_calls = row[0] or 0
        success_calls = row[1] or 0
        return {
            "total_calls": total_calls,
            "success_calls": success_calls,
            "failed_calls": row[2] or 0,
            "success_rate": success_calls / total_calls if total_calls else 0,
            "avg_duration_ms": row[3] or 0,
            "total_tokens": row[4] or 0,
            "total_cost": row[5] or 0,
            "period_days": days,
        }

    def cleanup_old_records(self, days: int = 30) -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                DELETE FROM calls
                WHERE datetime(timestamp) < datetime('now', ?)
                """,
                (f"-{days} days",),
            )
            return cursor.rowcount

    def vacuum(self) -> None:
        with self._get_connection() as conn:
            conn.execute("VACUUM")


_logger_instance: Optional[CallLogger] = None


def get_logger(db_path: str | Path | None = None) -> CallLogger:
    """Return the global call logger instance."""
    global _logger_instance
    if _logger_instance is None:
        _logger_instance = CallLogger(db_path)
    return _logger_instance
