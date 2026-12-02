"""Process-wide Prometheus metrics shared by API and workers."""

from prometheus_client import Counter
from prometheus_client import Gauge

CONTENT_JOBS = Counter(
    "hemist_content_jobs_total",
    "Content jobs by lifecycle event",
    ["event"],
)
PUBLICATION_ATTEMPTS = Counter(
    "hemist_publication_attempts_total",
    "Publication outbox attempts by lifecycle event",
    ["event", "destination"],
)
QUEUE_DEPTH = Gauge(
    "hemist_workflow_queue_depth",
    "Current workflow count by status",
    ["status"],
)
# Export zero-valued series on a fresh deployment as well.  This keeps
# dashboards and readiness smoke tests stable before the first workflow query.
for _status in ("queued", "retrying", "claimed", "running", "waiting_approval"):
    QUEUE_DEPTH.labels(_status).set(0)
OLDEST_QUEUED_AGE_SECONDS = Gauge(
    "hemist_oldest_queued_workflow_age_seconds",
    "Age of the oldest queued workflow in seconds",
)
