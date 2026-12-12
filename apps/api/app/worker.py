import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from celery import Celery


def broker_url() -> str:
    url = os.getenv("REDIS_URL", "redis://redis:6379/0")
    parts = urlsplit(url)
    if parts.scheme != "rediss":
        return url
    options = dict(parse_qsl(parts.query, keep_blank_values=True))
    options["ssl_cert_reqs"] = "required"
    return urlunsplit(parts._replace(query=urlencode(options)))


celery_app = Celery("resolveai", broker=broker_url())
celery_app.conf.imports = ("app.workflow_tasks", "app.engineering_tasks", "app.followups",
                           "app.evaluations")
celery_app.conf.beat_schedule = {
    "scan-due-followups": {"task": "app.followups.scheduled_followups", "schedule": 900.0},
    "reconcile-github-pull-requests": {"task": "app.followups.synchronize_pull_requests", "schedule": 900.0},
}
