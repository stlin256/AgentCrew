"""Append-only ledger for self-evolution transactions."""
from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class EvolutionEvent:
    """A single event in an evolution transaction."""

    transaction_id: str
    phase: str
    status: str
    message: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EvolutionLedger:
    """Append-only JSONL ledger for auditability and rollback decisions."""

    def __init__(self, path: str | Path = "data/evolution/ledger.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def new_transaction_id(self, prefix: str = "evo") -> str:
        return f"{prefix}-{uuid.uuid4().hex[:12]}"

    def append(
        self,
        transaction_id: str,
        phase: str,
        status: str,
        message: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> EvolutionEvent:
        event = EvolutionEvent(
            transaction_id=transaction_id,
            phase=phase,
            status=status,
            message=message,
            metadata=metadata or {},
        )
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")
        return event

    def read_events(self, limit: int | None = None) -> list[EvolutionEvent]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        if limit is not None:
            lines = lines[-limit:]
        events = []
        for line in lines:
            if not line.strip():
                continue
            payload = json.loads(line)
            events.append(EvolutionEvent(**payload))
        return events

    def summarize(self, limit: int = 20) -> dict[str, Any]:
        events = self.read_events(limit=limit)
        by_status: dict[str, int] = {}
        for event in events:
            by_status[event.status] = by_status.get(event.status, 0) + 1
        return {
            "ledger_path": str(self.path),
            "event_count": len(events),
            "latest_transaction_id": events[-1].transaction_id if events else None,
            "latest_status": events[-1].status if events else None,
            "status_counts": by_status,
            "events": [event.to_dict() for event in events],
        }
