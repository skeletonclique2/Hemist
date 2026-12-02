"""Smoke test the mounted production API surface without starting services."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app


def main() -> None:
    paths = {route.path for route in app.routes if getattr(route, "path", None)}
    required = {
        "/health",
        "/ready",
        "/auth/login",
        "/api/v1/content-jobs",
        "/api/v1/content-jobs/{job_id}",
        "/api/v1/content-jobs/{job_id}/steps",
        "/api/v1/content-jobs/{job_id}/cancel",
        "/api/v1/content-jobs/{job_id}/retry",
        "/api/v1/content-jobs/{job_id}/approve",
        "/api/v1/content-jobs/{job_id}/publish",
        "/api/v1/content-jobs/{job_id}/artifacts",
        "/api/v1/content-jobs/{job_id}/audit",
        "/api/v1/content-jobs/{job_id}/feedback",
        "/api/v1/learning/candidates",
        "/api/v1/learning/policies",
        "/api/v1/learning/policies/{policy_id}/evaluations",
        "/api/v1/learning/policies/{policy_id}/evaluate",
        "/api/v1/learning/policies/{policy_id}/promote",
    }
    missing = required - paths
    assert not missing, f"Missing routes: {sorted(missing)}"
    print(f"API surface smoke test: PASS ({len(paths)} routes mounted)")


if __name__ == "__main__":
    main()

