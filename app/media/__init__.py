"""Build and store the images that go with a finished piece.

Image files live under MEDIA_ROOT/<job_id>/ on the shared data volume; the
database records them as content artifacts (`cover_image`, `stock_image`).
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.formats import get_format
from app.media.generated import generate_cover_image
from app.media.headers import render_header_card
from app.media.stock import search_stock_images
from app.publishing.render import extract_title, split_sources


def media_root() -> Path:
    return Path(os.getenv("MEDIA_ROOT", "/app/data/media"))


def resolve_media_path(relative_path: str) -> Optional[Path]:
    """Return the absolute path for a stored file, refusing anything outside MEDIA_ROOT."""
    root = media_root().resolve()
    candidate = (root / relative_path).resolve()
    if root not in candidate.parents or not candidate.is_file():
        return None
    return candidate


def byline_for(profile: Dict[str, Any]) -> str:
    """'Name · Headline' from the job's profile snapshot."""
    identity = (profile or {}).get("identity", {})
    return " · ".join(part for part in (identity.get("name"), identity.get("headline")) if part) or "Hemist"


def build_media(job_id: str, content: str, topic: str, content_format: str,
                byline: str, image_query: str = "") -> List[Dict[str, Any]]:
    """Create the cover image and, if the author gave keywords, stock candidates."""
    body, _ = split_sources(content)
    title = extract_title(body, topic)
    spec = get_format(content_format)
    job_dir = media_root() / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    artifacts: List[Dict[str, Any]] = []

    generated = generate_cover_image(title)
    if generated:
        (job_dir / "cover-ai.png").write_bytes(generated)
        artifacts.append({
            "artifact_type": "cover_image",
            "content": f"{job_id}/cover-ai.png",
            "metadata": {"kind": "ai_generated", "alt": title, "mime": "image/png"},
        })

    card = render_header_card(title, kicker=spec.label, byline=byline)
    (job_dir / "cover.png").write_bytes(card)
    artifacts.append({
        "artifact_type": "cover_image",
        "content": f"{job_id}/cover.png",
        "metadata": {"kind": "branded", "alt": title, "mime": "image/png", "width": 1600, "height": 900},
    })

    if image_query.strip():
        for index, image in enumerate(search_stock_images(image_query), start=1):
            artifacts.append({
                "artifact_type": "stock_image",
                "content": image["url"],
                "metadata": {**image, "kind": "openverse", "index": index},
            })
    return artifacts
