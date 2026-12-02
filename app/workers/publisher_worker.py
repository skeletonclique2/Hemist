"""Durable outbox publisher for approved content artifacts.

The outbox record is claimed before the external call, so retries are visible
and publication requests remain idempotent at the application boundary.
"""

import asyncio
import os
from datetime import datetime, timezone

from sqlalchemy import select

from app.database.connection import AsyncSessionLocal
from app.database.models import ContentArtifact, PublicationAttempt
from app.social_media.medium_publisher import MediumPublisher
from app.core.metrics import PUBLICATION_ATTEMPTS


async def publish_one() -> bool:
    async with AsyncSessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(PublicationAttempt)
                .where(PublicationAttempt.status.in_(["queued", "retrying"]))
                .order_by(PublicationAttempt.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            attempt = result.scalar_one_or_none()
            if not attempt:
                return False
            attempt.status = "publishing"
            attempt.attempts += 1
            attempt_id = str(attempt.id)
            artifact_id = attempt.artifact_id
            destination = attempt.destination
            publish_status = attempt.request_data.get("publish_status", "draft")

        artifact = (await session.execute(
            select(ContentArtifact).where(ContentArtifact.id == artifact_id)
        )).scalar_one()
        try:
            if destination != "medium":
                raise ValueError(f"Unsupported publication destination: {destination}")
            # The Medium adapter uses the synchronous `requests` client. Keep
            # it off the worker event loop so one slow network call cannot
            # block polling for every other outbox record.
            publisher = MediumPublisher()
            result = await asyncio.to_thread(
                lambda: asyncio.run(publisher.publish_article(
                    {"title": artifact.artifact_metadata.get("title", "Hemist article"),
                     "content": artifact.content},
                    publish_status=publish_status,
                ))
            )
            if not result.get("success"):
                raise RuntimeError(result.get("error", "Publisher returned failure"))
            status = "published"
            error = None
        except Exception as exc:
            result = {"error": str(exc)}
            status = "retrying" if attempt.attempts < 3 else "failed"
            error = str(exc)

        async with session.begin():
            row = (await session.execute(
                select(PublicationAttempt).where(PublicationAttempt.id == attempt_id).with_for_update()
            )).scalar_one()
            row.status = status
            row.response_data = result
            row.error_message = error
            if status == "published":
                row.published_at = datetime.now(timezone.utc)
        PUBLICATION_ATTEMPTS.labels(status, destination).inc()
        return True


async def run_publisher(poll_seconds: float = 5.0) -> None:
    while True:
        processed = await publish_one()
        if not processed:
            await asyncio.sleep(poll_seconds)


if __name__ == "__main__":
    asyncio.run(run_publisher())
