"""Execute versioned cases from outside runtime agent prompts and knowledge."""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from uuid import uuid4

from sqlalchemy import select

from .database import SessionLocal
from .models import EngineeringProposal, EvaluationResult, EvaluationRun, Issue, PRDApproval
from .worker import celery_app

CASE_FILE = Path(__file__).resolve().parents[1] / "evaluations" / "cases.json"


def cases() -> list[dict]:
    loaded = json.loads(CASE_FILE.read_text(encoding="utf-8"))
    if len(loaded) < 30 or len({case["id"] for case in loaded}) != len(loaded):
        raise ValueError("Evaluation manifest needs at least 30 unique cases")
    return loaded


def execute_case(case: dict, live_models: bool = False,
                 organisation_id: int | None = None) -> tuple[str, dict, str | None]:
    kind = case["runner"]
    if kind == "pytest":
        selector = case["selector"]
        if not selector.startswith("tests/") or ".." in selector:
            return "failed", {"selector": selector}, "Invalid test selector"
        try:
            result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                     "--tb=no", selector], cwd=str(CASE_FILE.parent.parent),
                                    capture_output=True, text=True, timeout=90, check=False)
        except subprocess.TimeoutExpired:
            return "failed", {"selector": selector}, "Test timed out"
        return ("passed" if result.returncode == 0 else "failed",
                {"selector": selector, "exit_code": result.returncode},
                None if result.returncode == 0 else "Regression assertion failed")
    if kind == "live_classification":
        if not live_models:
            return "blocked", {}, "Live model evaluation was not requested"
        from .agent import decide
        try:
            result = decide({"conversation": [{"id": "request", "role": "user",
                                               "content": case["request"]}],
                             "related_issues": case.get("related_issues", [])})
        except Exception as exc:
            return "blocked", {"error_type": type(exc).__name__}, "Model connection unavailable"
        expected = case["expected_category"]
        from .model_provider import DEFAULT_OPENAI_MODEL, provider
        selected_provider = provider()
        actual = {"category": result.category, "asked_question": result.needs_more_information,
                  "question": result.question, "justification": result.justification,
                  "evidence_message_ids": result.evidence_message_ids,
                  "model": (os.getenv("OPENAI_FAST_MODEL") or DEFAULT_OPENAI_MODEL)
                    if selected_provider == "openai" else os.getenv("BEDROCK_MODEL_ID"),
                  "provider": selected_provider}
        return ("passed" if result.category == expected else "failed", actual,
                None if result.category == expected else "Classification differs from expected")
    if kind == "database_state":
        if organisation_id is None:
            return "failed", {}, "Organisation scope is required"
        with SessionLocal() as db:
            if case["check"] == "draft_pr":
                exists = db.scalar(select(EngineeringProposal.id).where(
                    EngineeringProposal.organisation_id == organisation_id,
                    EngineeringProposal.pr_state == "open",
                    EngineeringProposal.pr_url.is_not(None))) is not None
            elif case["check"] == "verified_resolution":
                exists = db.scalar(select(Issue.id).where(Issue.organisation_id == organisation_id,
                    Issue.status == "resolution_verified")) is not None
            elif case["check"] == "approved_prd":
                exists = db.scalar(select(PRDApproval.id).where(
                    PRDApproval.organisation_id == organisation_id,
                    PRDApproval.decision == "approved")) is not None
            else:
                return "failed", {}, "Unknown database check"
        return ("passed" if exists else "blocked", {"observed": exists},
                None if exists else "No real completed record exists yet")
    if kind == "integration_smoke":
        module = case["module"]
        if module not in {"app.smoke_runner", "app.smoke_investigation"}:
            return "failed", {}, "Unknown integration check"
        try:
            result = subprocess.run([sys.executable, "-m", module],
                cwd=str(CASE_FILE.parent.parent), capture_output=True, text=True,
                timeout=90, check=False)
        except subprocess.TimeoutExpired:
            return "failed", {"module": module}, "Integration timed out"
        return ("passed" if result.returncode == 0 else "blocked",
                {"module": module, "exit_code": result.returncode},
                None if result.returncode == 0 else "Integration did not complete")
    return "failed", {}, "Unknown evaluation runner"


@celery_app.task(max_retries=0)
def run_evaluations(run_id: str, live_models: bool = False):
    manifest = cases()
    with SessionLocal.begin() as db:
        run = db.get(EvaluationRun, run_id)
        if run is None:
            raise ValueError("Unknown evaluation run")
        if run.status == "completed":
            return {"id": run_id, "status": "completed"}
        run.status = "running"
        run.started_at = datetime.now(timezone.utc)
        run.case_count = len(manifest)
    for case in manifest:
        with SessionLocal() as db:
            if db.scalar(select(EvaluationResult.id).where(EvaluationResult.run_id == run_id,
                EvaluationResult.case_id == case["id"])) is not None:
                continue
        began = monotonic()
        try:
            status, actual, reason = execute_case(case, live_models, run.organisation_id)
        except Exception as exc:
            status, actual, reason = "failed", {"error_type": type(exc).__name__}, "Evaluation execution failed"
        with SessionLocal.begin() as db:
            run = db.get(EvaluationRun, run_id)
            db.add(EvaluationResult(id=str(uuid4()), run_id=run_id,
                organisation_id=run.organisation_id, case_id=case["id"],
                category=case["category"], status=status, actual=actual,
                reason=reason, duration_ms=round((monotonic() - began) * 1000),
                created_at=datetime.now(timezone.utc)))
    with SessionLocal.begin() as db:
        run = db.get(EvaluationRun, run_id)
        results = db.scalars(select(EvaluationResult).where(EvaluationResult.run_id == run_id)).all()
        run.passed_count = sum(item.status == "passed" for item in results)
        run.failed_count = sum(item.status == "failed" for item in results)
        run.blocked_count = sum(item.status == "blocked" for item in results)
        run.status = "completed"
        run.finished_at = datetime.now(timezone.utc)
    return {"id": run_id, "status": "completed"}
