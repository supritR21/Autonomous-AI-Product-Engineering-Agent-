"""Durable in-app follow-ups and read-only GitHub PR reconciliation."""
import logging
import re
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select

from .database import SessionLocal
from .engineering_tasks import github_call
from .models import (AuditEvent, EngineeringProposal, EngineeringTicket, FollowUp, Issue,
                     Message, PRDApproval, PRDVersion)
from .worker import celery_app

logger = logging.getLogger(__name__)
FOLLOWUP_INTERVAL = timedelta(hours=24)
MAX_ATTEMPTS = 3


def aware(value):
    return value if value is None or value.tzinfo else value.replace(tzinfo=timezone.utc)


def candidates(db):
    """Return active blockers with a stable resource key and intended recipient."""
    found = []
    for issue in db.scalars(select(Issue).where(Issue.status == "waiting_for_user")):
        question = db.scalar(select(Message).where(Message.issue_id == issue.id,
            Message.role == "assistant").order_by(Message.created_at.desc(), Message.id.desc()))
        if question:
            found.append((issue, "unanswered_question", question.id, issue.created_by))
    for version in db.scalars(select(PRDVersion).order_by(PRDVersion.issue_id,
                                                        PRDVersion.version_number.desc())):
        latest = db.scalar(select(PRDVersion.id).where(PRDVersion.issue_id == version.issue_id)
                           .order_by(PRDVersion.version_number.desc()))
        if latest != version.id:
            continue
        if db.scalar(select(PRDApproval.id).where(PRDApproval.prd_version_id == version.id)) is None:
            issue = db.get(Issue, version.issue_id)
            found.append((issue, "pending_prd_approval", version.id, issue.assignee_id))
    for proposal in db.scalars(select(EngineeringProposal).where(
        EngineeringProposal.status.in_(["awaiting_modification_approval", "ready_to_publish"]))):
        issue = db.get(Issue, proposal.issue_id)
        found.append((issue, "pending_patch_approval", proposal.id, issue.assignee_id))
    for ticket in db.scalars(select(EngineeringTicket).where(EngineeringTicket.status == "blocked")):
        issue = db.get(Issue, ticket.issue_id)
        found.append((issue, "blocked_ticket", ticket.id, ticket.assignee_id or issue.assignee_id))
    for proposal in db.scalars(select(EngineeringProposal).where(EngineeringProposal.pr_state == "open")):
        issue = db.get(Issue, proposal.issue_id)
        found.append((issue, "open_pull_request", proposal.id, issue.assignee_id))
    return found


def scan_followups(db, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    active = set()
    created = sent = escalated = completed = 0
    for issue, kind, resource_id, recipient_id in candidates(db):
        key = (issue.organisation_id, kind, resource_id)
        active.add(key)
        item = db.scalar(select(FollowUp).where(FollowUp.organisation_id == key[0],
            FollowUp.kind == key[1], FollowUp.resource_id == key[2]))
        if item is None:
            db.add(FollowUp(id=str(uuid4()), organisation_id=issue.organisation_id,
                issue_id=issue.id, kind=kind, resource_id=resource_id,
                recipient_id=recipient_id, status="pending", attempt_count=0,
                due_at=now + FOLLOWUP_INTERVAL, created_at=now))
            created += 1
            continue
        item.recipient_id = recipient_id
        if item.status in {"completed", "escalated"}:
            continue
        if aware(item.due_at) <= now:
            item.attempt_count += 1
            item.last_sent_at = now
            item.due_at = now + FOLLOWUP_INTERVAL
            item.status = "escalated" if item.attempt_count >= MAX_ATTEMPTS else "pending"
            db.add(AuditEvent(organisation_id=issue.organisation_id, issue_id=issue.id,
                actor_id="scheduler", action="followup:due", outcome=item.status,
                details={"followup_id": item.id, "kind": kind, "recipient_id": recipient_id,
                         "attempt": item.attempt_count}, created_at=now))
            sent += 1
            escalated += item.status == "escalated"
    for item in db.scalars(select(FollowUp).where(FollowUp.status.in_(["pending", "escalated"]))):
        if (item.organisation_id, item.kind, item.resource_id) not in active:
            item.status = "completed"
            completed += 1
    return {"created": created, "sent": sent, "escalated": escalated, "completed": completed}


def pr_number(repository: str, url: str) -> int:
    match = re.fullmatch(r"https://github\.com/" + re.escape(repository) + r"/pull/([1-9][0-9]*)/?", url)
    if not match:
        raise ValueError("Pull request URL does not match the approved repository")
    return int(match.group(1))


def sync_proposal_pr(db, proposal: EngineeringProposal) -> str:
    if not proposal.pr_url:
        raise ValueError("Proposal has no pull request")
    number = pr_number(proposal.repository, proposal.pr_url)
    data = github_call("GET", proposal.repository, f"/pulls/{number}")
    if (data.get("number") != number
            or data.get("base", {}).get("repo", {}).get("full_name") != proposal.repository
            or data.get("base", {}).get("ref") != proposal.base_ref
            or data.get("head", {}).get("ref") != proposal.branch):
        raise ValueError("GitHub returned a different pull request")
    state = "merged" if data.get("merged_at") else "open" if data.get("state") == "open" else "closed"
    previous = proposal.pr_state
    proposal.pr_number = number
    proposal.pr_state = state
    proposal.merged_at = datetime.fromisoformat(data["merged_at"].replace("Z", "+00:00")) if data.get("merged_at") else None
    if state != previous:
        issue = db.get(Issue, proposal.issue_id)
        if issue and issue.status not in {"resolution_verified", "reopened", "deployed"}:
            issue.status = {"open": "pr_open", "merged": "merged", "closed": "pr_closed"}[state]
        db.add(AuditEvent(organisation_id=proposal.organisation_id, issue_id=proposal.issue_id,
            actor_id="scheduler", action="github:pr_sync", outcome=state,
            details={"proposal_id": proposal.id, "pr_number": number},
            created_at=datetime.now(timezone.utc)))
    return state


@celery_app.task(max_retries=0)
def scheduled_followups():
    with SessionLocal.begin() as db:
        return scan_followups(db)


@celery_app.task(max_retries=0)
def synchronize_pull_requests():
    updated = failed = 0
    with SessionLocal() as db:
        ids = db.scalars(select(EngineeringProposal.id).where(EngineeringProposal.pr_url.is_not(None))).all()
    for proposal_id in ids:
        try:
            with SessionLocal.begin() as db:
                sync_proposal_pr(db, db.get(EngineeringProposal, proposal_id))
            updated += 1
        except Exception as exc:
            logger.warning("pull_request_sync_failed proposal_id=%s error_type=%s", proposal_id, type(exc).__name__)
            failed += 1
    return {"updated": updated, "failed": failed}
