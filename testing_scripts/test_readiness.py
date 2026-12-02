"""Readiness contract tests without requiring PostgreSQL or Redis."""

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.main as main_module


async def _run() -> None:
    original_db = main_module.check_db_health
    original_redis = main_module.check_redis_health
    original_url = os.environ.get("REDIS_URL")
    try:
        os.environ["REDIS_URL"] = "redis://test"

        async def unavailable():
            return False

        main_module.check_db_health = unavailable
        main_module.check_redis_health = unavailable
        response = await main_module.readiness_check()
        assert response.status_code == 503

        async def available():
            return True

        main_module.check_db_health = available
        main_module.check_redis_health = available
        response = await main_module.readiness_check()
        assert response == {"status": "ready", "database": True, "redis": True}
        print("readiness contract test: PASS")
    finally:
        main_module.check_db_health = original_db
        main_module.check_redis_health = original_redis
        if original_url is None:
            os.environ.pop("REDIS_URL", None)
        else:
            os.environ["REDIS_URL"] = original_url


if __name__ == "__main__":
    asyncio.run(_run())
