"""Openly licensed stock images from Openverse (no API key needed).

Only licences that allow commercial use are requested, and each result keeps
Openverse's attribution text so credits can be shown wherever it is used.
"""

from typing import Any, Dict, List

import requests
import structlog

logger = structlog.get_logger()

OPENVERSE_URL = "https://api.openverse.org/v1/images/"


def _https(url: Any) -> str:
    return url if isinstance(url, str) and url.startswith("https://") else ""


def search_stock_images(query: str, limit: int = 3, timeout: float = 15.0) -> List[Dict[str, Any]]:
    """Return up to `limit` wide, commercially usable images for an author-chosen query.

    Searches use keywords the author types: matching on article titles proved
    unreliable (unrelated photos for abstract tech topics), and an unrelated
    photo is worse than none.
    """
    query = query.strip()[:100]
    return _search(query, limit, timeout) if query else []


def _search(query: str, limit: int, timeout: float) -> List[Dict[str, Any]]:
    try:
        response = requests.get(
            OPENVERSE_URL,
            params={
                "q": query,
                "license_type": "commercial",
                "aspect_ratio": "wide",
                "size": "large",
                "mature": "false",
                "page_size": limit,
            },
            headers={"User-Agent": "Hemist/1.0 (content tool)"},
            timeout=timeout,
        )
        response.raise_for_status()
        results = response.json().get("results", [])
    except Exception as exc:  # Stock images are optional; never fail a job over them.
        logger.warning("Openverse search failed", query=query, error=str(exc))
        return []

    images = []
    for item in results[:limit]:
        url = _https(item.get("url"))
        if not url:
            continue
        images.append({
            "url": url,
            "thumbnail": _https(item.get("thumbnail")),
            "title": str(item.get("title") or "")[:200],
            "creator": str(item.get("creator") or "")[:200],
            "license": f"{item.get('license', '')} {item.get('license_version', '')}".strip(),
            "license_url": _https(item.get("license_url")),
            "landing_url": _https(item.get("foreign_landing_url")),
            "attribution": str(item.get("attribution") or "")[:500],
            "width": item.get("width"),
            "height": item.get("height"),
            "query": query,
        })
    return images
