"""Content job execution boundary.

The callable is intentionally independent of the queue implementation. It can be
invoked by Celery today and by Temporal activities later.
"""

import asyncio
from typing import Any, Dict
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select

from app.agents.coordinator import CoordinatorAgent
from app.database.connection import AsyncSessionLocal
from app.database.models import Workflow, WorkflowStep, ContentArtifact, PolicyVersion
from app.core.metrics import CONTENT_JOBS
from app.media import build_media, byline_for
from app.publishing.render import extract_title
import structlog

logger = structlog.get_logger()


async def media_artifacts(job_id: str, content: str, payload: Dict[str, Any]) -> list:
    """Build the cover image; a media failure never fails a finished piece."""
    try:
        return await asyncio.to_thread(
            build_media, job_id, content, payload["topic"],
            payload.get("content_format", "article"), byline_for(payload.get("profile_snapshot", {})),
        )
    except Exception as exc:
        logger.warning("Cover image generation failed", job_id=job_id, error=str(exc))
        return []


async def process_content_job(job_id: str) -> Dict[str, Any]:
    """Claim and execute one queued job, persisting terminal state."""
    parsed_id = UUID(job_id)
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Workflow).where(Workflow.id == parsed_id).with_for_update())
        job = result.scalar_one_or_none()
        if job is None:
            raise ValueError(f"Content job {job_id} does not exist")
        if job.status in {"completed", "cancelled", "waiting_approval"}:
            return {"job_id": job_id, "status": job.status, "result": job.workflow_data.get("result")}
        if job.status == "running":
            return {"job_id": job_id, "status": "already_running"}
        payload = dict(job.workflow_data)
        policy_result = await session.execute(select(PolicyVersion).where(
            PolicyVersion.status == "active",
            PolicyVersion.kind == "rubric",
        ).order_by(PolicyVersion.promoted_at.desc()))
        active_policy = policy_result.scalars().first()
        policy_config = active_policy.configuration if active_policy else {}
        attempts = int(payload.get("attempts", 0)) + 1
        job.status = "running"
        job.claimed_at = None
        job.workflow_data = {**payload, "attempts": attempts}
        step = WorkflowStep(
            workflow_id=parsed_id,
            step_name="content_generation",
            attempt=attempts,
            status="running",
            input_data={k: v for k, v in payload.items() if k not in {"result"}},
        )
        session.add(step)
        await session.commit()

    try:
        coordinator = CoordinatorAgent(f"coordinator_{job_id}", "Content Coordinator")
        result = await coordinator.execute({
            "topic": payload["topic"],
            "content_format": payload.get("content_format", "article"),
            "target_length": payload.get("target_length", 1500),
            "writing_style": payload.get("writing_style", "professional"),
            "target_quality": payload.get("target_quality", 0.85),
            "research_depth": payload.get("research_depth", "comprehensive"),
            "profile": payload.get("profile_snapshot", {}),
            "policy_config": policy_config,
        })
        terminal_status = "waiting_approval" if result.get("status") == "success" and payload.get("require_approval", True) else ("completed" if result.get("status") == "success" else "failed")
    except Exception as exc:
        result = {"status": "error", "error": str(exc)}
        terminal_status = "retrying" if attempts < 3 else "failed"

    async with AsyncSessionLocal() as session:
        result_row = await session.execute(select(Workflow).where(Workflow.id == parsed_id))
        job = result_row.scalar_one()
        if job.status == "cancelled":
            terminal_status = "cancelled"
        job.status = terminal_status
        job.claimed_at = None
        job.workflow_data = {**job.workflow_data, "result": result, "last_error": result.get("error")}
        step_result = await session.execute(select(WorkflowStep).where(
            WorkflowStep.workflow_id == parsed_id,
            WorkflowStep.attempt == attempts,
        ).order_by(WorkflowStep.started_at.desc()))
        persisted_step = step_result.scalars().first()
        if persisted_step:
            persisted_step.status = terminal_status
            persisted_step.output_data = result
            persisted_step.error_message = result.get("error")
            persisted_step.completed_at = datetime.now(timezone.utc)
        final_content = result.get("final_content")
        if final_content:
            for media in await media_artifacts(job_id, final_content, payload):
                session.add(ContentArtifact(
                    workflow_id=parsed_id,
                    artifact_type=media["artifact_type"],
                    content=media["content"],
                    artifact_metadata=media["metadata"],
                ))
            session.add(ContentArtifact(
                workflow_id=parsed_id,
                artifact_type="final_article",
                content=final_content,
                artifact_metadata={
                    "title": extract_title(final_content, payload["topic"]),
                    "content_format": payload.get("content_format", "article"),
                    "quality": result.get("final_quality"),
                    "attempt": attempts,
                    "research": (result.get("workflow_summary") or {}).get("research_phase", {}),
                    "evidence_review": (result.get("workflow_summary") or {}).get("editing_phase", {}).get("evidence_review", {}),
                },
            ))
        await session.commit()
    CONTENT_JOBS.labels(terminal_status).inc()
    return {"job_id": job_id, "status": terminal_status, "result": result}

