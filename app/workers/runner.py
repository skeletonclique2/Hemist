"""Simple durable polling worker.

This is a dependable local/single-host baseline. The same `process_content_job`
call can later be registered as a Celery task or Temporal activity.
"""

import asyncio
import os
from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy import select

from app.database.connection import AsyncSessionLocal
from app.database.models import Workflow, WorkerHeartbeat
from app.workers.content_worker import process_content_job


async def claim_next_job() -> Optional[str]:
    worker_id = os.getenv("WORKER_ID", os.getenv("HOSTNAME", "content-worker"))
    async with AsyncSessionLocal() as session:
        async with session.begin():
            stale_before = datetime.now(timezone.utc) - timedelta(
                seconds=int(os.getenv("WORKER_CLAIM_TIMEOUT_SECONDS", "900"))
            )
            await session.execute(
                Workflow.__table__.update()
                .where(Workflow.status == "claimed", Workflow.claimed_at < stale_before)
                .values(status="retrying", claimed_at=None)
            )
            result = await session.execute(
                select(Workflow)
                    .where(Workflow.status.in_(["queued", "retrying"]))
                .order_by(Workflow.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            job = result.scalar_one_or_none()
            if job is None:
                return None
            # The execution function sees running and would treat it as already
            # claimed, so the poller returns the ID after committing this claim.
            job.status = "claimed"
            job.claimed_at = datetime.now(timezone.utc)
            job.workflow_data = {**job.workflow_data, "claimed_by": worker_id}
            return str(job.id)


async def run_worker(poll_seconds: float = 2.0) -> None:
    """Continuously process queued jobs until interrupted."""
    worker_id = os.getenv("WORKER_ID", os.getenv("HOSTNAME", "content-worker"))
    while True:
        async with AsyncSessionLocal() as session:
            async with session.begin():
                heartbeat = (await session.execute(
                    select(WorkerHeartbeat).where(WorkerHeartbeat.worker_id == worker_id)
                )).scalar_one_or_none()
                if heartbeat is None:
                    session.add(WorkerHeartbeat(
                        worker_id=worker_id,
                        worker_type="content",
                        heartbeat_metadata={"pid": os.getpid()},
                    ))
                else:
                    heartbeat.last_seen = datetime.now(timezone.utc)
        job_id = await claim_next_job()
        if job_id:
            await process_content_job(job_id)
        else:
            await asyncio.sleep(poll_seconds)


if __name__ == "__main__":
    asyncio.run(run_worker())
