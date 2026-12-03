"""Optional AI-generated cover images.

Off unless IMAGE_GENERATION_PROVIDER=openai is set, because the current
OpenAI account has no credits. When off, Hemist uses branded header cards.
"""

import base64
import os
from typing import Optional

import structlog

logger = structlog.get_logger()


def generation_enabled() -> bool:
    return os.getenv("IMAGE_GENERATION_PROVIDER", "").lower() == "openai" and bool(os.getenv("OPENAI_API_KEY"))


def generate_cover_image(title: str) -> Optional[bytes]:
    """Return PNG bytes for an editorial illustration, or None if disabled/failed."""
    if not generation_enabled():
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        prompt = (
            f"Editorial illustration for an article titled '{title}'. Minimal, abstract, "
            "warm paper background (#F2EFE8), plum (#6F355C) and near-black accents. "
            "No text, no letters, no logos, no faces of real people."
        )
        result = client.images.generate(
            model=os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1"),
            prompt=prompt,
            size="1536x1024",
            n=1,
        )
        return base64.b64decode(result.data[0].b64_json)
    except Exception as exc:
        logger.warning("AI cover generation failed; using branded header", error=str(exc))
        return None
