"""Governed feedback-to-improvement loop.

This module deliberately produces candidates instead of mutating live behavior.
It is deterministic and dependency-light so it can run in a worker, scheduled
evaluation job, or offline test process.
"""

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping


QUALITY_SIGNALS = {"quality", "usefulness", "factuality", "citation_quality", "originality"}
SAFETY_SIGNALS = {"safety", "policy_violation", "hallucination"}


@dataclass(frozen=True)
class EvaluationDecision:
    passed: bool
    reason: str
    scores: Dict[str, float]


def aggregate_feedback(events: Iterable[Mapping[str, Any]]) -> Dict[str, float]:
    """Aggregate normalized feedback without mixing raw audience metrics."""
    buckets: Dict[str, List[float]] = {}
    for event in events:
        signal = str(event.get("signal", "")).lower()
        value = float(event.get("value", 0.0))
        if signal in QUALITY_SIGNALS or signal in SAFETY_SIGNALS:
            buckets.setdefault(signal, []).append(max(-1.0, min(1.0, value)))
    return {signal: sum(values) / len(values) for signal, values in buckets.items() if values}


def propose_candidate(
    active_policy: Mapping[str, Any],
    feedback_events: Iterable[Mapping[str, Any]],
    feedback_ids: Iterable[str] = (),
) -> Dict[str, Any]:
    """Create a versioned candidate configuration from feedback.

    The proposal is intentionally conservative: it adjusts rubric weights and
    review requirements, not model safety constraints or production data.
    """
    scores = aggregate_feedback(feedback_events)
    configuration = dict(active_policy.get("configuration", {}))
    rubric = dict(configuration.get("rubric", {}))
    if scores.get("factuality", 0.0) < 0:
        rubric["factuality_weight"] = min(1.0, float(rubric.get("factuality_weight", 0.25)) + 0.10)
        configuration["require_source_evidence"] = True
    if scores.get("usefulness", 0.0) < 0:
        rubric["usefulness_weight"] = min(1.0, float(rubric.get("usefulness_weight", 0.20)) + 0.05)
    if scores.get("quality", 0.0) < 0:
        configuration["editorial_review_rounds"] = min(5, int(configuration.get("editorial_review_rounds", 1)) + 1)
    configuration["rubric"] = rubric
    current_version = str(active_policy.get("version", "0.0.0"))
    try:
        major, minor, patch = (int(part) for part in current_version.split(".")[:3])
    except ValueError:
        major, minor, patch = 0, 0, 0
    return {
        "name": active_policy.get("name", "default-content-policy"),
        "kind": "rubric",
        "version": f"{major}.{minor}.{patch + 1}",
        "configuration": configuration,
        "created_from_feedback_ids": list(feedback_ids),
        "source_scores": scores,
        "status": "candidate",
    }


def evaluate_candidate(
    candidate_scores: Mapping[str, float],
    control_scores: Mapping[str, float],
    *,
    minimum_factuality: float = 0.80,
    maximum_safety_violations: float = 0.0,
    minimum_quality_lift: float = 0.02,
) -> EvaluationDecision:
    """Apply promotion gates to a candidate against the active control."""
    candidate_factuality = float(candidate_scores.get("factuality", 0.0))
    candidate_safety = float(candidate_scores.get("safety_violations", 0.0))
    candidate_quality = float(candidate_scores.get("quality", 0.0))
    control_quality = float(control_scores.get("quality", 0.0))
    lift = candidate_quality - control_quality
    scores = {"quality_lift": lift, "factuality": candidate_factuality, "safety_violations": candidate_safety}
    if candidate_factuality < minimum_factuality:
        return EvaluationDecision(False, "factuality gate failed", scores)
    if candidate_safety > maximum_safety_violations:
        return EvaluationDecision(False, "safety gate failed", scores)
    if lift < minimum_quality_lift:
        return EvaluationDecision(False, "minimum quality lift gate failed", scores)
    return EvaluationDecision(True, "all promotion gates passed", scores)

