"""Local personal-brand profile used to personalize content jobs.

The profile is intentionally file-backed for local-first use. It can later be
migrated to a user-scoped database table without changing the API contract.
"""

from copy import deepcopy
import json
import os
from pathlib import Path
from typing import Any, Dict


PROFILE_PATH = Path(
    os.getenv(
        "HEMIST_PROFILE_PATH",
        str(Path(__file__).resolve().parents[2] / "config" / "haris_profile.json"),
    )
)

# Generic starting profile. The real author profile is personal data: it lives
# in the git-ignored file at PROFILE_PATH (config/haris_profile.json locally,
# /app/data/haris_profile.json in Docker) and is edited from the Voice page.
DEFAULT_PROFILE: Dict[str, Any] = {
    "identity": {
        "name": "Your name",
        "headline": "Your headline",
        "location": "",
        "linkedin_handle": "",
        "linkedin_url": "",
    },
    "professional_summary": "One or two sentences on what you do and what you write about.",
    "expertise": [],
    "work_history": [],
    "education": [],
    "languages": [],
    "audience": ["technical professionals"],
    "content_goals": ["Share practical, well-sourced lessons from your field"],
    "content_pillars": [],
    "voice": {
        "tone": "clear, direct, practical",
        "style_rules": [
            "Prefer concrete lessons over generic motivation",
            "Explain trade-offs and failure modes honestly",
            "Avoid exaggerated claims and empty hype",
        ],
        "avoid": ["clickbait", "unsupported statistics", "fake personal experiences", "overconfident certainty"],
        "sample_writing": [],
        "rhetorical_patterns": [],
    },
    "research": {
        "public_sources": [],
        "observed_themes": [],
        "creator_benchmarking": "",
        "style_analysis": {},
    },
    "source_notes": {},
}

def load_profile() -> Dict[str, Any]:
    if not PROFILE_PATH.exists():
        return deepcopy(DEFAULT_PROFILE)
    try:
        return json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return deepcopy(DEFAULT_PROFILE)


def save_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROFILE_PATH.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return profile


def merge_profile(patch: Dict[str, Any]) -> Dict[str, Any]:
    profile = load_profile()

    def merge(target: Dict[str, Any], updates: Dict[str, Any]) -> None:
        for key, value in updates.items():
            if isinstance(value, dict) and isinstance(target.get(key), dict):
                merge(target[key], value)
            else:
                target[key] = value

    merge(profile, patch)
    return save_profile(profile)
