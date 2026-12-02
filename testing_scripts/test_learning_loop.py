"""Dependency-light tests for governed self-improvement behavior."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.learning import aggregate_feedback, evaluate_candidate, propose_candidate


def test_feedback_is_aggregated_by_allowed_signal():
    scores = aggregate_feedback([
        {"signal": "factuality", "value": 0.8},
        {"signal": "factuality", "value": 1.0},
        {"signal": "clicks", "value": 1.0},  # raw audience metric is not a quality label
    ])
    assert scores == {"factuality": 0.9}


def test_candidate_is_versioned_and_conservative():
    candidate = propose_candidate(
        {"name": "content", "version": "1.2.3", "configuration": {}},
        [{"signal": "factuality", "value": -1.0}],
        ["feedback-1"],
    )
    assert candidate["version"] == "1.2.4"
    assert candidate["status"] == "candidate"
    assert candidate["configuration"]["require_source_evidence"] is True


def test_promotion_requires_quality_factuality_and_safety():
    passed = evaluate_candidate(
        {"quality": 0.90, "factuality": 0.95, "safety_violations": 0},
        {"quality": 0.85},
    )
    failed = evaluate_candidate(
        {"quality": 0.95, "factuality": 0.70, "safety_violations": 0},
        {"quality": 0.80},
    )
    assert passed.passed is True
    assert failed.passed is False


if __name__ == "__main__":
    test_feedback_is_aggregated_by_allowed_signal()
    test_candidate_is_versioned_and_conservative()
    test_promotion_requires_quality_factuality_and_safety()
    print("learning loop test: PASS")

