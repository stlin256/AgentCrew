"""Scoring and recommendations for self-evolution outcomes."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .reporting import EvolutionReport, EvolutionReportStore


@dataclass(slots=True)
class EvolutionScore:
    """Score for one evolution report."""

    report_id: str
    transaction_id: str
    score: int
    recommendation: str
    reasons: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EvolutionScorer:
    """Convert apply reports into keep/rollback/iterate recommendations."""

    def __init__(self, report_store: EvolutionReportStore):
        self.report_store = report_store

    def score_report(self, report: EvolutionReport) -> EvolutionScore:
        score = 50
        reasons: list[str] = []

        if report.status == "passed":
            score += 35
            reasons.append("validation passed")
        elif report.status == "failed":
            score -= 40
            reasons.append("validation failed")
        elif report.status == "blocked":
            score -= 20
            reasons.append("application blocked")

        validation = report.metadata.get("validation", {})
        results = validation.get("results", []) if isinstance(validation, dict) else []
        if results:
            passed_checks = sum(1 for item in results if item.get("passed"))
            failed_checks = len(results) - passed_checks
            score += passed_checks * 5
            score -= failed_checks * 15
            reasons.append(f"{passed_checks} validation checks passed")
            if failed_checks:
                reasons.append(f"{failed_checks} validation checks failed")

        if report.metadata.get("proposal_id"):
            score += 5
            reasons.append("linked to proposal")

        if "rolled back" in report.summary.lower() or report.metadata.get("rolled_back"):
            score -= 25
            reasons.append("rollback occurred")

        score = max(0, min(100, score))
        recommendation = self._recommend(score, report.status)
        return EvolutionScore(
            report_id=report.report_id,
            transaction_id=report.transaction_id,
            score=score,
            recommendation=recommendation,
            reasons=reasons,
            metadata={
                "report_status": report.status,
                "report_type": report.report_type,
                "proposal_id": report.metadata.get("proposal_id"),
            },
        )

    def score_recent(self, limit: int = 20, report_type: str = "proposal_apply") -> dict[str, Any]:
        reports = [report for report in self.report_store.read() if report.report_type == report_type]
        reports = reports[-limit:]
        scores = [self.score_report(report) for report in reports]
        average = sum(score.score for score in scores) / len(scores) if scores else 0
        recommendations: dict[str, int] = {}
        for score in scores:
            recommendations[score.recommendation] = recommendations.get(score.recommendation, 0) + 1
        return {
            "report_count": len(reports),
            "report_type": report_type,
            "average_score": average,
            "recommendations": recommendations,
            "scores": [score.to_dict() for score in scores],
        }

    def _recommend(self, score: int, status: str) -> str:
        if status == "failed" or score < 40:
            return "rollback_or_rework"
        if score < 75:
            return "iterate"
        return "keep"
