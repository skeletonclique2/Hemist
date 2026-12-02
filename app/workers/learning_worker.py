"""Scheduled feedback aggregation for governed self-improvement."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import asyncio
import os
import structlog

from sqlalchemy import select

from app.core.learning import propose_candidate
from app.database.connection import AsyncSessionLocal
from app.database.models import FeedbackEvent, PolicyVersion, EvaluationRun

logger = structlog.get_logger()


async def generate_candidate_from_recent_feedback(
    lookback_hours: int = 24,
    minimum_events: int = 5,
) -> Optional[Dict[str, Any]]:
    """Create one candidate from recent feedback, or return None.

    This is intentionally candidate-only. Promotion remains an explicit,
    evaluated control-plane action.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    async with AsyncSessionLocal() as session:
        feedback_result = await session.execute(select(FeedbackEvent).where(
            FeedbackEvent.created_at >= cutoff
        ).order_by(FeedbackEvent.created_at.asc()))
        feedback = feedback_result.scalars().all()
        if len(feedback) < minimum_events:
            return None

        policy_result = await session.execute(select(PolicyVersion).where(
            PolicyVersion.status == "active",
            PolicyVersion.kind == "rubric",
        ).order_by(PolicyVersion.promoted_at.desc()))
        active = policy_result.scalars().first()
        active_policy = {
            "name": active.name if active else "default-content-policy",
            "version": active.version if active else "0.0.0",
            "configuration": active.configuration if active else {},
        }
        candidate = propose_candidate(
            active_policy,
            [{"signal": event.signal, "value": event.value} for event in feedback],
            [str(event.id) for event in feedback],
        )
        row = PolicyVersion(
            name=candidate["name"],
            kind=candidate["kind"],
            version=candidate["version"],
            configuration=candidate["configuration"],
            status="candidate",
            created_from_feedback_ids=candidate["created_from_feedback_ids"],
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        # Record an explicit pending evaluation. The worker must never infer a
        # promotion decision from noisy audience data alone.
        evaluation = EvaluationRun(
            policy_version_id=row.id,
            dataset_name="recent-feedback-pending-review",
            scores={"source_scores": candidate.get("source_scores", {}), "needs_offline_eval": True},
            passed="pending",
        )
        session.add(evaluation)
        await session.commit()
        return {
            "id": str(row.id),
            "version": row.version,
            "status": row.status,
            "evaluation_status": evaluation.passed,
        }


async def run_learning_worker(interval_hours: int = 6) -> None:
    """Periodically generate candidates from recent feedback."""
    while True:
        try:
            await generate_candidate_from_recent_feedback(
                lookback_hours=int(os.getenv("LEARNING_LOOKBACK_HOURS", "24")),
                minimum_events=int(os.getenv("LEARNING_MINIMUM_EVENTS", "5")),
            )
        except Exception as exc:
            # A failed learning pass must not terminate the long-lived worker.
            # The next interval will retry; production logging is handled by the
            # process supervisor and structured application logs.
            logger.error("Learning worker pass failed", error=str(exc))
        await asyncio.sleep(interval_hours * 3600)


if __name__ == "__main__":
    asyncio.run(run_learning_worker())

