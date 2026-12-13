import os
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from celery import shared_task
from botocore.exceptions import ClientError, NoCredentialsError
from pydantic import ValidationError
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from sqlalchemy import select, text

from .agent import build_graph
from .database import SessionLocal
from .models import ActivityEvent, Classification, Issue, Message, WorkflowRun
from .model_provider import StructuredOutputFailure
from .worker import celery_app


def event(db, issue_id: str, run_id: str, kind: str, payload: dict):
    db.add(ActivityEvent(issue_id=issue_id, run_id=run_id, kind=kind, payload=payload))


def interruption_question(result: dict, issue_id: str) -> str | None:
    for item in result.get("__interrupt__", ()):
        payload = getattr(item, "value", None)
        if not isinstance(payload, dict) or payload.get("type", "USER_INPUT_REQUIRED") != "USER_INPUT_REQUIRED":
            continue
        if payload.get("issue_id", issue_id) != issue_id:
            raise ValueError("Interrupt belongs to another issue")
        question = payload.get("question")
        if isinstance(question, str) and question.strip():
            return question.strip()
    return None


def assistant_message(db, issue_id: str, run_id: str, kind: str, content: str):
    message_id = str(uuid5(NAMESPACE_URL, f"resolveai:{run_id}:{kind}"))
    if db.get(Message, message_id) is None:
        db.add(Message(id=message_id, issue_id=issue_id, sender_id="agent",
                       role="assistant", content=content))


def persist_classification(db, issue: Issue, run_id: str, state: dict) -> None:
    """Keep a completed triage decision even if a later graph node fails."""
    if state.get("run_id") != run_id or state.get("issue_id") != issue.id or state.get("reuse_classification"):
        return
    category = state.get("category")
    confidence = state.get("confidence")
    justification = state.get("justification")
    if category not in {"bug", "new_feature", "enhancement", "configuration_or_operational", "duplicate"} \
            or not isinstance(confidence, (float, int)) or not 0 <= confidence <= 1 \
            or not isinstance(justification, str) or not justification.strip():
        return
    classification_id = str(uuid5(NAMESPACE_URL, f"resolveai:{run_id}:classification"))
    if db.get(Classification, classification_id) is not None:
        return
    evidence_ids = state.get("evidence_message_ids") or []
    db.add(Classification(id=classification_id, issue_id=issue.id, category=category,
                          confidence=confidence, justification=justification, evidence_ids=evidence_ids))
    issue.classification = category
    event(db, issue.id, run_id, "classification", {"category": category, "confidence": confidence,
         "justification": justification, "evidence_message_ids": evidence_ids})


def model_conversation(db, issue_id: str) -> list[dict]:
    previous_runs = db.scalars(select(WorkflowRun.id).where(
        WorkflowRun.issue_id == issue_id)).all()
    generated_updates = {str(uuid5(NAMESPACE_URL, f"resolveai:{previous_id}:{kind}"))
        for previous_id in previous_runs for kind in ("outcome", "failure")}
    return [{"id": message.id, "role": message.role, "content": message.content}
            for message in db.scalars(select(Message).where(Message.issue_id == issue_id)
                .order_by(Message.created_at, Message.id))
            if message.id not in generated_updates]


def outcome_summary(issue: Issue, state: dict, related: list[dict]) -> str:
    if issue.root_cause:
        return (f"Investigation finding: {issue.root_cause}\n\n"
                "Review the recorded evidence and engineering proposal before approving a change.")
    if state.get("category") == "duplicate":
        cited = set(state.get("evidence_message_ids", []))
        candidate = next((item for item in related if item["id"] in cited), None)
        if candidate:
            return (f"Potential related request: {candidate['title']} "
                    f"(ID {candidate['id']}, status: {candidate.get('status') or 'unknown'}).\n\n"
                    f"Reason recorded by the classifier: {state.get('justification', '')}\n\n"
                    "Review the related request before deciding whether to continue this investigation.")
    if state.get("product_status") == "awaiting_conflict_decision":
        return "The product workflow found a requirement conflict. Review the recorded stakeholder statements and provide an authorised decision in the PRD section."
    if state.get("product_status") == "prd_draft":
        return "A PRD draft was recorded. Review its requirements, open decisions and approval status before generating engineering tickets."
    if state.get("investigation_status") == "escalated":
        return "The investigation did not establish a verified root cause. Review the evidence and provide additional context or escalate to an engineer."
    category = (state.get("category") or "unclassified").replace("_", " ")
    return f"This run classified the request as {category}. No verified investigation result was recorded."


def failure_state(exc: Exception) -> tuple[str, str]:
    if isinstance(exc, StructuredOutputFailure):
        return ("blocked" if exc.category == "refusal" else "failed", str(exc))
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
                conversation = model_conversation(db, run.issue_id)
                prior_classification = db.scalar(select(Classification).where(
                    Classification.issue_id == run.issue_id).order_by(
                    Classification.created_at.desc(), Classification.id.desc()))
                related = [{"id": other.id, "title": other.title, "description": other.description[:500],
                            "classification": other.classification, "status": other.status,
                            "root_cause": other.root_cause[:500] if other.root_cause else None}
                           for other in db.scalars(select(Issue).where(Issue.organisation_id == issue.organisation_id,
                               Issue.id != issue.id, Issue.classification != "duplicate")
                               .order_by(Issue.created_at.desc()).limit(20))]
                if issue.classification == "duplicate":
                    related = []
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
                    "reuse_classification": bool(prior_classification and
                        prior_classification.category != "duplicate"),
                    **({"category": prior_classification.category,
                        "confidence": prior_classification.confidence,
                        "justification": prior_classification.justification,
                        "evidence_message_ids": prior_classification.evidence_ids}
                       if prior_classification and prior_classification.category != "duplicate" else {}),
                }
                result = graph.invoke(graph_input, config=config, recursion_limit=30)
                state = graph.get_state(config).values
            with SessionLocal.begin() as db:
                run = db.get(WorkflowRun, run_id)
                issue = db.get(Issue, run.issue_id)
                persist_classification(db, issue, run_id, state)
                if result.get("__interrupt__"):
                    question = interruption_question(result, issue.id)
                    if not question:
                        raise RuntimeError("Graph interrupted without a valid user-input question")
                    assistant_message(db, issue.id, run_id, "question", question)
                    issue.status = "waiting_for_user"
                    run.status = "waiting_for_user"
                    event(db, issue.id, run_id, "question", {"content": question})
                else:
                    issue.status = ("duplicate" if state.get("category") == "duplicate" else
                                    state.get("investigation_status") or state.get("product_status") or "classified")
                    run.status = "completed"
                    assistant_message(db, issue.id, run_id, "outcome", outcome_summary(issue, state, related))
                    event(db, issue.id, run_id, "run_completed", {})
                run.finished_at = datetime.now(timezone.utc)
        except Exception as exc:
            checkpoint_state = {}
            if "checkpoint_url" in locals() and "config" in locals():
                try:
                    with PostgresSaver.from_conn_string(checkpoint_url) as recovery_saver:
                        saved = recovery_saver.get_tuple(config)
                        checkpoint_state = saved.checkpoint.get("channel_values", {}) if saved else {}
                except Exception:
                    pass
            with SessionLocal.begin() as db:
                failed = db.get(WorkflowRun, run_id)
                if failed is not None:
                    failed.status, failed.error = failure_state(exc)
                    failed.finished_at = datetime.now(timezone.utc)
                    issue = db.get(Issue, failed.issue_id)
                    persist_classification(db, issue, run_id, checkpoint_state)
                    issue.status = failed.status
                    assistant_message(db, issue.id, run_id, "failure",
                                      f"The workflow stopped: {failed.error}\n\nYou can retry this run or add more context.")
                    event(db, issue.id, run_id, "run_failed", {"reason": failed.error})
            raise
