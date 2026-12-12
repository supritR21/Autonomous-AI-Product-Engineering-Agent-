"""Run the deterministic evaluation manifest and print only measured totals."""
from uuid import uuid4

from .database import SessionLocal
from .evaluations import run_evaluations
from .models import EvaluationRun, Organisation


def main():
    run_id = str(uuid4())
    with SessionLocal.begin() as db:
        if db.get(Organisation, 1) is None:
            raise RuntimeError("Demo organisation is not seeded")
        db.add(EvaluationRun(id=run_id, organisation_id=1, requested_by="local_verification",
            status="pending", case_count=0, passed_count=0, failed_count=0, blocked_count=0))
    run_evaluations.run(run_id, False)
    with SessionLocal() as db:
        run = db.get(EvaluationRun, run_id)
        print({"run_id": run.id, "cases": run.case_count, "passed": run.passed_count,
               "failed": run.failed_count, "blocked": run.blocked_count})


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print({"status": "failed", "error_type": type(exc).__name__})
        raise SystemExit(1) from None
