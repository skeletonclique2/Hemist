"""Fail-safe deployment checks that do not require external services."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    env = os.environ.copy()
    env["ENVIRONMENT"] = "production"
    env["SECRET_KEY"] = ""
    result = subprocess.run(
        [sys.executable, "-c", "import app.core.security"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "SECRET_KEY must be configured in production" in result.stderr
    print("failure-mode security test: PASS")


if __name__ == "__main__":
    main()

