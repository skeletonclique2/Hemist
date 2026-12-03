import asyncio

from fastapi import APIRouter, Depends, HTTPException, status, Header
from fastapi.responses import FileResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from typing import List, Dict, Any, Optional
from uuid import UUID
import os
import structlog

from app.database.connection import get_db, check_db_health, check_redis_health
from app.database.models import Agent, AgentState, Workflow, WorkflowStep, ContentArtifact, PublicationAttempt, AuditEvent, FeedbackEvent, PolicyVersion, EvaluationRun, WorkerHeartbeat
from app.core.security import get_current_user, RoleChecker
from app.core.contracts import ContentJobRequest, FeedbackEvent as FeedbackEventRequest, CandidateRequest, EvaluationRequest, PublicationRequest, MediaRequest
from app.core.learning import propose_candidate, evaluate_candidate
from app.core.metrics import CONTENT_JOBS, PUBLICATION_ATTEMPTS, QUEUE_DEPTH, OLDEST_QUEUED_AGE_SECONDS
from app.core.profile import load_profile, merge_profile
from app.media import build_media, byline_for, resolve_media_path
from app.publishing.render import build_export_zip, extract_title

logger = structlog.get_logger()
router = APIRouter()


def _workflow_response(workflow: Workflow) -> Dict[str, Any]:
    """Serialize the durable job record without leaking internal ORM state."""
    return {
        "id": str(workflow.id),
        "name": workflow.name,
        "status": workflow.status,
        "input": workflow.workflow_data,
        "created_at": workflow.created_at.isoformat() if workflow.created_at else None,
        "updated_at": workflow.updated_at.isoformat() if workflow.updated_at else None,
    }


@router.get("/profile", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def get_personal_brand_profile() -> Dict[str, Any]:
    """Return the local personal-brand profile used for personalization."""
    return load_profile()


@router.patch("/profile", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def update_personal_brand_profile(profile_patch: Dict[str, Any]) -> Dict[str, Any]:
    """Update editable profile/voice fields without requiring LinkedIn OAuth."""
    return merge_profile(profile_patch)

@router.get("/health")
async def api_health_check():
    """API health check endpoint"""
    return {
        "status": "healthy",
        "service": "ai-agents-api",
        "version": "1.0.0"
    }

@router.get("/agents", response_model=List[Dict[str, Any]], dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def get_agents(db: AsyncSession = Depends(get_db)):
    """Get all agents in the system"""
    try:
        result = await db.execute(select(Agent))
        agents = result.scalars().all()
        
        return [
            {
                "id": str(agent.id),
                "name": agent.name,
                "type": agent.agent_type,
                "status": agent.status,
                "created_at": agent.created_at.isoformat() if agent.created_at else None
            }
            for agent in agents
        ]
    except Exception as e:
        logger.error("Failed to fetch agents", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch agents"
        )

@router.get("/agents/{agent_name}/status", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def get_agent_status(agent_name: str, db: AsyncSession = Depends(get_db)):
    """Get status of a specific agent"""
    try:
        result = await db.execute(
            select(Agent).where(Agent.name == agent_name)
        )
        agent = result.scalar_one_or_none()
        
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent '{agent_name}' not found"
            )
        
        return {
            "name": agent.name,
            "type": agent.agent_type,
            "status": agent.status,
            "last_updated": agent.updated_at.isoformat() if agent.updated_at else None
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch agent status for {agent_name}", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch agent status"
        )

@router.get("/workflows", response_model=List[Dict[str, Any]], dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def get_workflows(db: AsyncSession = Depends(get_db)):
    """Get all workflows in the system"""
    try:
        result = await db.execute(select(Workflow))
        workflows = result.scalars().all()
        
        return [_workflow_response(workflow) for workflow in workflows]
    except Exception as e:
        logger.error("Failed to fetch workflows", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch workflows"
        )

@router.post("/workflows", dependencies=[Depends(RoleChecker(["admin"]))])
async def create_workflow(
    workflow_data: Dict[str, Any],
    db: AsyncSession = Depends(get_db)
):
    """Create a new workflow"""
    try:
        workflow = Workflow(
            name=workflow_data.get("name", "Unnamed Workflow"),
            workflow_data=workflow_data,
            status="pending"
        )
        
        db.add(workflow)
        await db.commit()
        await db.refresh(workflow)
        
        logger.info(f"Created workflow: {workflow.name}")
        
        return {
            "id": str(workflow.id),
            "name": workflow.name,
            "status": workflow.status,
            "created_at": workflow.created_at.isoformat() if workflow.created_at else None
        }
    except Exception as e:
        logger.error("Failed to create workflow", error=str(e))
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create workflow"
        )


@router.post("/content-jobs", status_code=status.HTTP_202_ACCEPTED,
             dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def create_content_job(
    request: ContentJobRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    """Create a durable content job record.

    Execution is deliberately separated from request handling. A worker will claim
    queued records, which lets us add Celery or Temporal without changing this API.
    """
    try:
        data = request.model_dump()
        # Snapshot the profile at job creation so later profile edits do not
        # silently change the context of an already-running job.
        data["profile_snapshot"] = load_profile()
        request_key = idempotency_key or data.get("idempotency_key")
        if request_key:
            data["idempotency_key"] = request_key
            result = await db.execute(select(Workflow).where(
                Workflow.workflow_data["idempotency_key"].as_string() == request_key
            ))
            existing = result.scalar_one_or_none()
            if existing:
                return _workflow_response(existing)

        job = Workflow(
            name=f"Content job: {request.topic}",
            workflow_data=data,
            status="queued",
        )
        db.add(job)
        await db.commit()
        await db.refresh(job)
        CONTENT_JOBS.labels("created").inc()
        logger.info("Created content job", job_id=str(job.id), topic=request.topic)
        return _workflow_response(job)
    except Exception as exc:
        await db.rollback()
        logger.error("Failed to create content job", error=str(exc))
        raise HTTPException(status_code=500, detail="Failed to create content job")


@router.get("/content-jobs/{job_id}", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def get_content_job(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Return the durable state of a content job."""
    result = await db.execute(select(Workflow).where(Workflow.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Content job not found")
    return _workflow_response(job)


@router.get("/content-jobs/{job_id}/steps", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def get_content_job_steps(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Return durable phase/attempt history for operators and the frontend."""
    job_result = await db.execute(select(Workflow).where(Workflow.id == job_id))
    if not job_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Content job not found")
    result = await db.execute(select(WorkflowStep).where(
        WorkflowStep.workflow_id == job_id
    ).order_by(WorkflowStep.started_at.asc()))
    return [
        {
            "id": str(step.id),
            "step_name": step.step_name,
            "attempt": step.attempt,
            "status": step.status,
            "error": step.error_message,
            "started_at": step.started_at.isoformat() if step.started_at else None,
            "completed_at": step.completed_at.isoformat() if step.completed_at else None,
        }
        for step in result.scalars().all()
    ]


@router.post("/content-jobs/{job_id}/cancel", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def cancel_content_job(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Cancel a queued/retrying job without deleting its audit history."""
    result = await db.execute(select(Workflow).where(Workflow.id == job_id).with_for_update())
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Content job not found")
    if job.status in {"completed", "failed", "cancelled"}:
        return {"id": str(job.id), "status": job.status, "changed": False}
    if job.status not in {"queued", "claimed", "retrying"}:
        raise HTTPException(status_code=409, detail=f"Job cannot be cancelled from status '{job.status}'")
    job.status = "cancelled"
    await db.commit()
    return {"id": str(job.id), "status": job.status, "changed": True}


@router.post("/content-jobs/{job_id}/retry", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def retry_content_job(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Requeue a terminal failure while preserving prior step history."""
    result = await db.execute(select(Workflow).where(Workflow.id == job_id).with_for_update())
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Content job not found")
    if job.status not in {"failed", "cancelled"}:
        raise HTTPException(status_code=409, detail="Only failed or cancelled jobs can be retried")
    job.status = "queued"
    job.workflow_data = {
        **job.workflow_data,
        "attempts": 0,
        "last_error": None,
        "retry_requested": True,
    }
    await db.commit()
    return {"id": str(job.id), "status": job.status, "changed": True}


@router.post("/content-jobs/{job_id}/approve", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def approve_content_job(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Approve a generated artifact before any future publishing side effect."""
    result = await db.execute(select(Workflow).where(Workflow.id == job_id).with_for_update())
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Content job not found")
    if job.status == "completed":
        return {"id": str(job.id), "status": job.status, "changed": False}
    if job.status != "waiting_approval":
        raise HTTPException(status_code=409, detail=f"Job is not awaiting approval: {job.status}")
    job.status = "completed"
    job.workflow_data = {**job.workflow_data, "approved": True}
    db.add(AuditEvent(workflow_id=job.id, actor="api", event_type="content_approved", details={"job_id": str(job.id)}))
    await db.commit()
    CONTENT_JOBS.labels("approved").inc()
    return {"id": str(job.id), "status": job.status, "changed": True}


@router.post("/content-jobs/{job_id}/publish", status_code=status.HTTP_202_ACCEPTED,
             dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def queue_publication(
    job_id: UUID,
    request: PublicationRequest,
    db: AsyncSession = Depends(get_db),
):
    """Queue an approved artifact for an idempotent external publication attempt."""
    job_result = await db.execute(select(Workflow).where(Workflow.id == job_id))
    job = job_result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Content job not found")
    if not job.workflow_data.get("approved"):
        raise HTTPException(status_code=409, detail="Job must be approved before publishing")
    if request.destination == "linkedin" and request.publish_status != "public":
        raise HTTPException(status_code=422, detail="LinkedIn has no drafts: posting is immediate and public. Set publish_status to 'public' to confirm.")
    artifact_result = await db.execute(select(ContentArtifact).where(
        ContentArtifact.workflow_id == job_id,
        ContentArtifact.artifact_type == "final_article",
    ).order_by(ContentArtifact.created_at.desc()))
    artifact = artifact_result.scalars().first()
    if not artifact:
        raise HTTPException(status_code=409, detail="No final article artifact available")
    existing_result = await db.execute(select(PublicationAttempt).where(
        PublicationAttempt.idempotency_key == request.idempotency_key
    ))
    existing = existing_result.scalar_one_or_none()
    if existing:
        return {"id": str(existing.id), "status": existing.status, "changed": False}
    attempt = PublicationAttempt(
        workflow_id=job_id,
        artifact_id=artifact.id,
        destination=request.destination,
        idempotency_key=request.idempotency_key,
        request_data={"publish_status": request.publish_status, "cover": request.cover, "tags": request.tags},
        status="queued",
    )
    db.add(attempt)
    db.add(AuditEvent(
        workflow_id=job.id,
        actor="api",
        event_type="publication_queued",
        details={"destination": request.destination, "idempotency_key": request.idempotency_key,
                 "publish_status": request.publish_status, "cover": request.cover},
    ))
    await db.commit()
    await db.refresh(attempt)
    PUBLICATION_ATTEMPTS.labels("queued", request.destination).inc()
    return {"id": str(attempt.id), "status": attempt.status, "changed": True}


@router.get("/content-jobs/{job_id}/artifacts", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def get_content_job_artifacts(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Return generated artifacts for preview/export/publishing adapters."""
    job_result = await db.execute(select(Workflow).where(Workflow.id == job_id))
    if not job_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Content job not found")
    result = await db.execute(select(ContentArtifact).where(
        ContentArtifact.workflow_id == job_id
    ).order_by(ContentArtifact.created_at.asc()))
    return [
        {
            "id": str(artifact.id),
            "artifact_type": artifact.artifact_type,
            "content": artifact.content,
            "metadata": artifact.artifact_metadata,
            "created_at": artifact.created_at.isoformat() if artifact.created_at else None,
        }
        for artifact in result.scalars().all()
    ]


async def _job_and_article(job_id: UUID, db: AsyncSession):
    job = (await db.execute(select(Workflow).where(Workflow.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Content job not found")
    article = (await db.execute(select(ContentArtifact).where(
        ContentArtifact.workflow_id == job_id,
        ContentArtifact.artifact_type == "final_article",
    ).order_by(ContentArtifact.created_at.desc()))).scalars().first()
    if not article:
        raise HTTPException(status_code=409, detail="No final article artifact available")
    return job, article


@router.post("/content-jobs/{job_id}/media", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def rebuild_content_media(job_id: UUID, request: MediaRequest, db: AsyncSession = Depends(get_db)):
    """Rebuild the branded cover and, given keywords, find Openverse stock candidates."""
    job, article = await _job_and_article(job_id, db)
    data = job.workflow_data
    media = await asyncio.to_thread(
        build_media, str(job_id), article.content, data.get("topic", ""),
        data.get("content_format", "article"), byline_for(data.get("profile_snapshot", {})),
        request.image_query,
    )
    await db.execute(delete(ContentArtifact).where(
        ContentArtifact.workflow_id == job_id,
        ContentArtifact.artifact_type.in_(["cover_image", "stock_image"]),
    ))
    for item in media:
        db.add(ContentArtifact(workflow_id=job_id, artifact_type=item["artifact_type"],
                               content=item["content"], artifact_metadata=item["metadata"]))
    await db.commit()
    return {
        "cover_images": sum(1 for m in media if m["artifact_type"] == "cover_image"),
        "stock_images": sum(1 for m in media if m["artifact_type"] == "stock_image"),
    }


@router.get("/content-jobs/{job_id}/media/{artifact_id}", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def get_content_media(job_id: UUID, artifact_id: UUID, db: AsyncSession = Depends(get_db)):
    """Serve a stored cover image file."""
    artifact = (await db.execute(select(ContentArtifact).where(
        ContentArtifact.id == artifact_id,
        ContentArtifact.workflow_id == job_id,
        ContentArtifact.artifact_type == "cover_image",
    ))).scalar_one_or_none()
    path = resolve_media_path(artifact.content) if artifact else None
    if not path:
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(path, media_type=(artifact.artifact_metadata or {}).get("mime", "image/png"))


@router.get("/content-jobs/{job_id}/export", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def export_content_bundle(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Zip with Markdown, HTML, LinkedIn text, cover image and image credits."""
    job, article = await _job_and_article(job_id, db)
    media = (await db.execute(select(ContentArtifact).where(
        ContentArtifact.workflow_id == job_id,
        ContentArtifact.artifact_type.in_(["cover_image", "stock_image"]),
    ))).scalars().all()
    cover_png = None
    for item in media:
        if item.artifact_type == "cover_image" and (item.artifact_metadata or {}).get("kind") == "branded":
            path = resolve_media_path(item.content)
            cover_png = path.read_bytes() if path else None
    stock = [item.artifact_metadata for item in media if item.artifact_type == "stock_image"]
    title = extract_title(article.content, job.workflow_data.get("topic", "Hemist"))
    bundle = build_export_zip(article.content, title, job.workflow_data.get("content_format", "article"),
                              cover_png, stock)
    return Response(bundle, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="hemist-{str(job_id)[:8]}.zip"'})


@router.get("/content-jobs/{job_id}/publications", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def list_content_publications(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Return every publication attempt for a job, newest first."""
    result = await db.execute(select(PublicationAttempt).where(
        PublicationAttempt.workflow_id == job_id
    ).order_by(PublicationAttempt.created_at.desc()))
    return [
        {
            "id": str(row.id),
            "destination": row.destination,
            "status": row.status,
            "attempts": row.attempts,
            "request": row.request_data,
            "url": (row.response_data or {}).get("url"),
            "error": row.error_message,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "published_at": row.published_at.isoformat() if row.published_at else None,
        }
        for row in result.scalars().all()
    ]


@router.get("/content-jobs/{job_id}/audit", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def get_content_job_audit(job_id: UUID, db: AsyncSession = Depends(get_db)):
    """Return the immutable decision and side-effect history for a job."""
    job_result = await db.execute(select(Workflow).where(Workflow.id == job_id))
    if not job_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Content job not found")
    result = await db.execute(select(AuditEvent).where(
        AuditEvent.workflow_id == job_id
    ).order_by(AuditEvent.created_at.asc()))
    return [
        {
            "id": str(event.id),
            "actor": event.actor,
            "event_type": event.event_type,
            "details": event.details,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }
        for event in result.scalars().all()
    ]


@router.post("/content-jobs/{job_id}/feedback", status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def record_content_feedback(
    job_id: UUID,
    request: FeedbackEventRequest,
    db: AsyncSession = Depends(get_db),
):
    """Record feedback as immutable training/evaluation evidence."""
    if request.job_id != str(job_id):
        raise HTTPException(status_code=400, detail="Feedback job_id does not match URL")
    job_result = await db.execute(select(Workflow).where(Workflow.id == job_id))
    if not job_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Content job not found")
    event = FeedbackEvent(
        workflow_id=job_id,
        source=request.source,
        signal=request.signal,
        value=request.value,
        label=request.label,
        comment=request.comment,
        event_metadata=request.metadata,
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return {
        "id": str(event.id),
        "job_id": str(event.workflow_id),
        "source": event.source,
        "signal": event.signal,
        "value": event.value,
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }


@router.get("/learning/feedback", dependencies=[Depends(RoleChecker(["admin", "user"]))])
async def list_learning_feedback(
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    """List recent feedback evidence for the authenticated workspace UI."""
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 500")
    result = await db.execute(
        select(FeedbackEvent, Workflow)
        .join(Workflow, FeedbackEvent.workflow_id == Workflow.id)
        .order_by(FeedbackEvent.created_at.desc())
        .limit(limit)
    )
    rows = result.all()
    return [
        {
            "id": str(event.id),
            "job_id": str(event.workflow_id),
            "job_name": workflow.name,
            "topic": (workflow.workflow_data or {}).get("topic", ""),
            "source": event.source,
            "signal": event.signal,
            "value": event.value,
            "label": event.label,
            "comment": event.comment,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }
        for event, workflow in rows
    ]


@router.post("/learning/candidates", status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(RoleChecker(["admin"]))])
async def create_learning_candidate(request: CandidateRequest, db: AsyncSession = Depends(get_db)):
    """Create an immutable candidate policy from reviewed feedback."""
    candidate = propose_candidate(
        request.active_policy,
        [event.model_dump() for event in request.feedback],
        request.feedback_ids or [event.job_id for event in request.feedback],
    )
    row = PolicyVersion(
        name=candidate["name"],
        kind=candidate["kind"],
        version=candidate["version"],
        configuration=candidate["configuration"],
        status="candidate",
        created_from_feedback_ids=candidate["created_from_feedback_ids"],
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {
        "id": str(row.id),
        "name": row.name,
        "version": row.version,
        "status": row.status,
        "source_scores": candidate.get("source_scores", {}),
    }


@router.get("/learning/policies", dependencies=[Depends(RoleChecker(["admin"]))])
async def list_learning_policies(db: AsyncSession = Depends(get_db)):
    """List policy versions for audit and operator review."""
    result = await db.execute(select(PolicyVersion).order_by(PolicyVersion.created_at.desc()))
    return [
        {
            "id": str(policy.id),
            "name": policy.name,
            "kind": policy.kind,
            "version": policy.version,
            "status": policy.status,
            "created_at": policy.created_at.isoformat() if policy.created_at else None,
            "promoted_at": policy.promoted_at.isoformat() if policy.promoted_at else None,
        }
        for policy in result.scalars().all()
    ]


@router.get("/learning/policies/{policy_id}/evaluations", dependencies=[Depends(RoleChecker(["admin"]))])
async def list_policy_evaluations(policy_id: UUID, db: AsyncSession = Depends(get_db)):
    """List evaluation evidence for one policy candidate."""
    policy_result = await db.execute(select(PolicyVersion).where(PolicyVersion.id == policy_id))
    if not policy_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Policy not found")
    result = await db.execute(select(EvaluationRun).where(
        EvaluationRun.policy_version_id == policy_id
    ).order_by(EvaluationRun.created_at.desc()))
    return [
        {
            "id": str(evaluation.id),
            "dataset_name": evaluation.dataset_name,
            "scores": evaluation.scores,
            "passed": evaluation.passed,
            "created_at": evaluation.created_at.isoformat() if evaluation.created_at else None,
        }
        for evaluation in result.scalars().all()
    ]


@router.post("/learning/policies/{policy_id}/evaluate", status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(RoleChecker(["admin"]))])
async def evaluate_learning_candidate(
    policy_id: UUID,
    request: EvaluationRequest,
    db: AsyncSession = Depends(get_db),
):
    """Evaluate and record a candidate; evaluation does not promote it."""
    policy_result = await db.execute(select(PolicyVersion).where(PolicyVersion.id == policy_id))
    policy = policy_result.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy candidate not found")
    decision = evaluate_candidate(request.candidate_scores, request.control_scores)
    evaluation = EvaluationRun(
        policy_version_id=policy_id,
        dataset_name=request.dataset_name,
        scores=decision.scores,
        passed="passed" if decision.passed else "failed",
    )
    db.add(evaluation)
    await db.commit()
    await db.refresh(evaluation)
    return {
        "id": str(evaluation.id),
        "policy_id": str(policy_id),
        "passed": decision.passed,
        "reason": decision.reason,
        "scores": decision.scores,
    }


@router.post("/learning/policies/{policy_id}/promote",
             dependencies=[Depends(RoleChecker(["admin"]))])
async def promote_learning_candidate(policy_id: UUID, db: AsyncSession = Depends(get_db)):
    """Promote only a candidate with a recorded passing evaluation."""
    policy_result = await db.execute(select(PolicyVersion).where(PolicyVersion.id == policy_id))
    policy = policy_result.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy candidate not found")
    evaluation_result = await db.execute(select(EvaluationRun).where(
        EvaluationRun.policy_version_id == policy_id,
        EvaluationRun.passed == "passed",
    ))
    if evaluation_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=409, detail="Policy has not passed evaluation")
    active_result = await db.execute(select(PolicyVersion).where(
        PolicyVersion.status == "active",
        PolicyVersion.id != policy_id,
    ).with_for_update())
    for active_policy in active_result.scalars().all():
        active_policy.status = "retired"
    policy.status = "active"
    from datetime import datetime, timezone
    policy.promoted_at = datetime.now(timezone.utc)
    db.add(AuditEvent(
        actor="api",
        event_type="policy_promoted",
        details={"policy_id": str(policy.id), "version": policy.version, "kind": policy.kind},
    ))
    await db.commit()
    return {"id": str(policy.id), "version": policy.version, "status": policy.status}

@router.get("/system/status")
async def get_system_status():
    """Get overall system status"""
    database_ok = await check_db_health()
    redis_configured = bool(os.getenv("REDIS_URL"))
    redis_ok = await check_redis_health() if redis_configured else False
    worker_status = "unknown"
    worker_count = 0
    queue_depth = {}
    oldest_queued_age_seconds = None
    if database_ok:
        try:
            from datetime import datetime, timezone, timedelta
            from app.database.connection import AsyncSessionLocal
            async with AsyncSessionLocal() as db:
                heartbeats = (await db.execute(select(WorkerHeartbeat))).scalars().all()
                worker_count = len(heartbeats)
                cutoff = datetime.now(timezone.utc) - timedelta(seconds=int(os.getenv("WORKER_STALE_SECONDS", "90")))
                worker_status = "connected" if any(h.last_seen and h.last_seen >= cutoff for h in heartbeats) else "stale"
                status_rows = (await db.execute(select(Workflow.status))).scalars().all()
                for workflow_status in ("queued", "retrying", "claimed", "running", "waiting_approval"):
                    count = status_rows.count(workflow_status)
                    queue_depth[workflow_status] = count
                    QUEUE_DEPTH.labels(workflow_status).set(count)
                oldest = (await db.execute(
                    select(Workflow.created_at).where(Workflow.status.in_(["queued", "retrying"])).order_by(Workflow.created_at.asc()).limit(1)
                )).scalar_one_or_none()
                if oldest:
                    oldest_queued_age_seconds = max(0.0, (datetime.now(timezone.utc) - oldest).total_seconds())
                    OLDEST_QUEUED_AGE_SECONDS.set(oldest_queued_age_seconds)
                else:
                    OLDEST_QUEUED_AGE_SECONDS.set(0)
        except Exception as exc:
            logger.warning("Failed to read worker heartbeat", error=str(exc))
            worker_status = "unavailable"
    overall = "operational" if database_ok and (not redis_configured or redis_ok) and worker_status == "connected" else "degraded"
    return {
        "status": overall,
        "components": {
            "database": "connected" if database_ok else "unavailable",
            "redis": "connected" if redis_ok else ("unavailable" if redis_configured else "not_configured"),
            "agents": "available",
            "workflows": "worker_dependent",
            "workers": worker_status,
            "worker_count": worker_count,
            "queue_depth": queue_depth,
            "oldest_queued_age_seconds": oldest_queued_age_seconds,
        },
        "version": "1.0.0"
    }
