"""Recommendation generation for autonomous evolution loops."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .scoring import EvolutionScorer


@dataclass(slots=True)
class EvolutionRecommendation:
    action: str
    priority: str
    reason: str
    transaction_id: str | None = None
    report_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EvolutionRecommender:
    """Turn report scores into concrete next-step recommendations."""

    def __init__(self, scorer: EvolutionScorer):
        self.scorer = scorer

    def recommend(self, limit: int = 20) -> dict[str, Any]:
        scored = self.scorer.score_recent(limit=limit)
        recommendations: list[EvolutionRecommendation] = []

        for item in scored["scores"]:
            if item["recommendation"] == "keep":
                recommendations.append(
                    EvolutionRecommendation(
                        action="keep",
                        priority="low",
                        reason="Evolution scored high and validation passed.",
                        transaction_id=item["transaction_id"],
                        report_id=item["report_id"],
                        metadata={"score": item["score"], "reasons": item["reasons"], **item.get("metadata", {})},
                    )
                )
            elif item["recommendation"] == "iterate":
                recommendations.append(
                    EvolutionRecommendation(
                        action="plan_followup",
                        priority="medium",
                        reason="Evolution is acceptable but should be improved in a follow-up proposal.",
                        transaction_id=item["transaction_id"],
                        report_id=item["report_id"],
                        metadata={"score": item["score"], "reasons": item["reasons"], **item.get("metadata", {})},
                    )
                )
            else:
                recommendations.append(
                    EvolutionRecommendation(
                        action="rollback_or_rework",
                        priority="high",
                        reason="Evolution failed or scored too low; rework before further application.",
                        transaction_id=item["transaction_id"],
                        report_id=item["report_id"],
                        metadata={"score": item["score"], "reasons": item["reasons"], **item.get("metadata", {})},
                    )
                )

        next_action = "observe"
        if any(item.priority == "high" for item in recommendations):
            next_action = "rework_failed_evolutions"
        elif any(item.priority == "medium" for item in recommendations):
            next_action = "plan_followup_iterations"
        elif recommendations:
            next_action = "preserve_and_monitor"

        return {
            "next_action": next_action,
            "score_summary": scored,
            "recommendations": [item.to_dict() for item in recommendations],
        }
