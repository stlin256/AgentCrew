"""Evolution report storage."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class EvolutionReport:
    report_id: str
    transaction_id: str
    report_type: str
    status: str
    summary: str
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EvolutionReportStore:
    """JSONL report store for automation-friendly evolution outcomes."""

    def __init__(self, path: str | Path = "data/evolution/reports.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(
        self,
        transaction_id: str,
        report_type: str,
        status: str,
        summary: str,
        metadata: dict[str, Any] | None = None,
    ) -> EvolutionReport:
        report = EvolutionReport(
            report_id=f"report-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
            transaction_id=transaction_id,
            report_type=report_type,
            status=status,
            summary=summary,
            metadata=metadata or {},
        )
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(report.to_dict(), ensure_ascii=False) + "\n")
        return report

    def read(self, limit: int | None = None) -> list[EvolutionReport]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        if limit is not None:
            lines = lines[-limit:]
        reports = []
        for line in lines:
            if line.strip():
                reports.append(EvolutionReport(**json.loads(line)))
        return reports

    def summarize(self, limit: int = 20) -> dict[str, Any]:
        reports = self.read(limit=limit)
        by_status: dict[str, int] = {}
        by_type: dict[str, int] = {}
        for report in reports:
            by_status[report.status] = by_status.get(report.status, 0) + 1
            by_type[report.report_type] = by_type.get(report.report_type, 0) + 1
        return {
            "report_path": str(self.path),
            "report_count": len(reports),
            "statuses": by_status,
            "types": by_type,
            "reports": [report.to_dict() for report in reports],
        }
