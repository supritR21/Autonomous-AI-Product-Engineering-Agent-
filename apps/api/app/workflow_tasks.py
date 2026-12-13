import os
from datetime import datetime, timezone
from uuid import uuid4

from celery import shared_task
from botocore.exceptions import ClientError, NoCredentialsError
from pydantic import ValidationError
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from sqlalchemy import select, text

from .agent import build_graph
from .database import SessionLocal
from .models import ActivityEvent, Classification, Issue, Message, WorkflowRun
from .worker import celery_app


def event(db, issue_id: str, run_id: str, kind: str, payload: dict):
    db.add(ActivityEvent(issue_id=issue_id, run_id=run_id, kind=kind, payload=payload))


def failure_state(exc: Exception) -> tuple[str, str]:
    if isinstance(exc, ValidationError) and any(item.get("type") == "json_invalid" for item in exc.errors()):
        return ("failed", "The model returned an invalid structured response. Retry the workflow or select a stronger model.")
    body = getattr(exc, "body", None)
    code = getattr(exc, "code", None) or (body.get("code") if isinstance(body, dict) else None)
    if getattr(exc, "status_code", None) == 429 and code in {"insufficient_quota", "billing_hard_limit_reached"}:
        return ("blocked", "OpenAI API quota is exhausted. Add billing credit or select another model provider before retrying.")
    if isinstance(exc, ClientError):
        error = exc.response.get("Error", {})
        if error.get("Code") == "ValidationException" and error.get("Message") == "Operation not allowed":
            return ("blocked", "Amazon Bedrock denied model invocation for this AWS account. Check account verification, model access and IAM permissions in the Bedrock console before retrying.")
    if isinstance(exc, NoCredentialsError) or any(
        term in str(exc) for term in ("OPENAI_API_KEY", "BEDROCK_MODEL_ID", "AWS_REGION")
    ):
        return ("blocked", str(exc)[:1000])
    return ("failed", str(exc)[:1000])


@celery_app.task(bind=True, max_retries=3)
def execute_run(self, run_id: str, resume: dict | None = None):
    with SessionLocal() as lock_db:
        run = lock_db.get(WorkflowRun, run_id)
        if run is None:
            raise ValueError("Unknown workflow run")
        if lock_db.bind.dialect.name == "postgresql":
            acquired = lock_db.scalar(text("SELECT pg_try_advisory_xact_lock(hashtext(:key))"), {"key": run.issue_id})
            if not acquired:
                raise self.retry(countdown=5)
        try:
            with SessionLocal.begin() as db:
                run = db.get(WorkflowRun, run_id)
                if run.status not in {"pending", "running"}:
                    return
                run.status = "running"
                run.started_at = datetime.now(timezone.utc)
                event(db, run.issue_id, run_id, "run_started", {})
            with SessionLocal() as db:
                issue = db.get(Issue, run.issue_id)
                conversation = [{"id": m.id, "role": m.role, "content": m.content}
                                for m in db.scalars(select(Message).where(Message.issue_id == run.issue_id).order_by(Message.created_at, Message.id))]
                related = [{"id": other.id, "title": other.title, "description": other.description[:500],
                            "classification": other.classification}
                           for other in db.scalars(select(Issue).where(Issue.organisation_id == issue.organisation_id,
                               Issue.id != issue.id).order_by(Issue.created_at.desc()).limit(20))]
            checkpoint_url = (os.getenv("MIGRATION_DATABASE_URL") or os.environ["DATABASE_URL"]).replace(
                "postgresql+psycopg://", "postgresql://", 1)
            with PostgresSaver.from_conn_string(checkpoint_url) as saver:
                saver.setup()
                graph = build_graph(saver,
                    enable_investigation=os.getenv("ENABLE_INVESTIGATION", "false").lower() == "true",
                    enable_product=os.getenv("ENABLE_PRODUCT", "false").lower() == "true")
                config = {"configurable": {"thread_id": run.issue_id}}
                if resume:
                    graph.update_state(config, {"run_id": run_id, "actor_id": issue.created_by})
                graph_input = Command(resume=resume) if resume else {
                    "issue_id": run.issue_id, "organisation_id": issue.organisation_id,
                    "actor_id": issue.created_by, "run_id": run_id,
                    "conversation": conversation, "related_issues": related,
                }
                result = graph.invoke(graph_input, config=config, recursion_limit=30)
                state = graph.get_state(config).values
            with SessionLocal.begin() as db:
                run = db.get(WorkflowRun, run_id)
                issue = db.get(Issue, run.issue_id)
                if state.get("category"):
                    db.add(Classification(id=str(uuid4()), issue_id=issue.id,
                                          category=state["category"], confidence=state["confidence"],
                                          justification=state["justification"],
                                          evidence_ids=state.get("evidence_message_ids", [])))
                    issue.classification = state["category"]
                    event(db, issue.id, run_id, "classification", {"category": state["category"],
                         "confidence": state["confidence"], "justification": state["justification"],
                         "evidence_message_ids": state.get("evidence_message_ids", [])})
                if result.get("__interrupt__"):
                    question = state.get("question")
                    if not question:
                        raise RuntimeError("Graph interrupted without a question")
                    db.add(Message(id=str(uuid4()), issue_id=issue.id, sender_id="agent", role="assistant", content=question))
                    issue.status = "waiting_for_user"
                    run.status = "waiting_for_user"
                    event(db, issue.id, run_id, "question", {"content": question})
                else:
                    issue.status = ("duplicate" if state.get("category") == "duplicate" else
                                    state.get("investigation_status") or state.get("product_status") or "classified")
                    run.status = "completed"
                    event(db, issue.id, run_id, "run_completed", {})
                run.finished_at = datetime.now(timezone.utc)
        except Exception as exc:
            with SessionLocal.begin() as db:
                failed = db.get(WorkflowRun, run_id)
                if failed is not None:
                    failed.status, failed.error = failure_state(exc)
                    failed.finished_at = datetime.now(timezone.utc)
                    issue = db.get(Issue, failed.issue_id)
                    issue.status = failed.status
                    event(db, issue.id, run_id, "run_failed", {"reason": failed.error})
            raise
