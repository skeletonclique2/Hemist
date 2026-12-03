"""Durable outbox publisher for approved content artifacts.

The outbox record is claimed before the external call, so retries are visible
and publication requests remain idempotent at the application boundary.
"""

import asyncio
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests
from sqlalchemy import select

from app.database.connection import AsyncSessionLocal
from app.database.models import ContentArtifact, PublicationAttempt, Workflow
from app.media import resolve_media_path
from app.publishing.render import extract_title, to_linkedin_text, to_medium_markdown
from app.social_media.linkedin_publisher import LinkedInPublisher
from app.social_media.medium_publisher import MediumPublisher
from app.core.metrics import PUBLICATION_ATTEMPTS

MAX_STOCK_BYTES = 10 * 1024 * 1024


def choose_cover(cover: str, artifacts: List[ContentArtifact]) -> Optional[Dict[str, Any]]:
    """Resolve the requested cover to {'bytes'|'url', 'caption'} or None."""
    if cover == "none":
        return None
    if cover.startswith("stock:"):
        index = int(cover.split(":", 1)[1])
        for artifact in artifacts:
            meta = artifact.artifact_metadata or {}
            if artifact.artifact_type == "stock_image" and meta.get("index") == index:
                return {"url": artifact.content, "caption": meta.get("attribution", "")}
        raise ValueError(f"Stock image {index} is not available for this job")
    covers = [a for a in artifacts if a.artifact_type == "cover_image"]
    # Prefer an AI-generated cover when one exists, else the branded card.
    covers.sort(key=lambda a: (a.artifact_metadata or {}).get("kind") != "ai_generated")
    for artifact in covers:
        path = resolve_media_path(artifact.content)
        if path:
            return {"bytes": path.read_bytes(), "caption": ""}
    return None


def _download_stock(url: str) -> bytes:
    response = requests.get(url, timeout=30, stream=True)
    response.raise_for_status()
    data = response.raw.read(MAX_STOCK_BYTES + 1, decode_content=True)
    if len(data) > MAX_STOCK_BYTES:
        raise ValueError("Stock image is larger than 10 MB")
    return data


def publish_to_medium(piece: Dict[str, Any], cover: Optional[Dict[str, Any]], publish_status: str) -> Dict[str, Any]:
    if not os.getenv("MEDIUM_ACCESS_TOKEN"):
        raise RuntimeError("MEDIUM_ACCESS_TOKEN is not configured")
    publisher = MediumPublisher()
    cover_url, caption = None, ""
    if cover and cover.get("bytes"):
        cover_url = asyncio.run(publisher.upload_image(cover["bytes"]))
    elif cover:
        cover_url, caption = cover["url"], cover["caption"]
    return asyncio.run(publisher.publish_article(
        {"title": piece["title"],
         "content": to_medium_markdown(piece["content"], cover_url, caption),
         "tags": piece["tags"]},
        publish_status=publish_status,
    ))


def publish_to_linkedin(piece: Dict[str, Any], cover: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    text = to_linkedin_text(piece["content"], piece["content_format"], piece.get("canonical_url"))
    image = None
    if cover and cover.get("bytes"):
        image = cover["bytes"]
    elif cover:
        image = _download_stock(cover["url"])
        if cover["caption"]:
            text = f"{text}\n\nImage: {cover['caption']}"[:3000]
    return LinkedInPublisher().publish(text, image_bytes=image, image_title=piece["title"])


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
            attempts = attempt.attempts
            workflow_id = attempt.workflow_id
            artifact_id = attempt.artifact_id
            destination = attempt.destination
            request_data = dict(attempt.request_data or {})

        try:
            # Reads get their own transaction so the status update below can begin a new one.
            async with session.begin():
                artifact = (await session.execute(
                    select(ContentArtifact).where(ContentArtifact.id == artifact_id)
                )).scalar_one()
                job = (await session.execute(select(Workflow).where(Workflow.id == workflow_id))).scalar_one()
                media = (await session.execute(select(ContentArtifact).where(
                    ContentArtifact.workflow_id == workflow_id,
                    ContentArtifact.artifact_type.in_(["cover_image", "stock_image"]),
                ))).scalars().all()
                canonical_url = None
                if destination == "linkedin":
                    medium = (await session.execute(select(PublicationAttempt).where(
                        PublicationAttempt.workflow_id == workflow_id,
                        PublicationAttempt.destination == "medium",
                        PublicationAttempt.status == "published",
                    ).order_by(PublicationAttempt.published_at.desc()))).scalars().first()
                    canonical_url = (medium.response_data or {}).get("url") if medium else None

            piece = {
                "title": (artifact.artifact_metadata or {}).get("title")
                         or extract_title(artifact.content, job.workflow_data.get("topic", "Hemist article")),
                "content": artifact.content,
                "content_format": job.workflow_data.get("content_format", "article"),
                "tags": request_data.get("tags", [])[:5],
                "canonical_url": canonical_url,
            }
            cover = choose_cover(request_data.get("cover", "branded"), list(media))
            # Adapters use synchronous HTTP clients; keep them off the event loop.
            if destination == "medium":
                result = await asyncio.to_thread(
                    publish_to_medium, piece, cover, request_data.get("publish_status", "draft"))
            elif destination == "linkedin":
                result = await asyncio.to_thread(publish_to_linkedin, piece, cover)
            else:
                raise ValueError(f"Unsupported publication destination: {destination}")
            if not result.get("success"):
                raise RuntimeError(result.get("error", "Publisher returned failure"))
            status = "published"
            error = None
        except Exception as exc:
            result = {"error": str(exc)}
            status = "retrying" if attempts < 3 else "failed"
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
