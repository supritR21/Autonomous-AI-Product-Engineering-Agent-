"""Explicit ownership, delivery and requester-verified resolution transitions."""
from datetime import datetime, timezone

from sqlalchemy import select

from .models import AuditEvent, EngineeringProposal, EngineeringTicket, Issue, Membership, PRDVersion
from .product import prd_is_approved


def audit(db, issue: Issue, actor_id: str, action: str, outcome: str, details: dict):
    db.add(AuditEvent(organisation_id=issue.organisation_id, issue_id=issue.id,
        actor_id=actor_id, action=action, outcome=outcome, details=details,
        created_at=datetime.now(timezone.utc)))


def assign_issue(db, issue: Issue, actor_id: str, assignee_id: str):
    if db.scalar(select(Membership.id).where(Membership.organisation_id == issue.organisation_id,
                                         Membership.user_id == assignee_id)) is None:
        raise ValueError("Assignee must belong to this organisation")
    issue.assignee_id = assignee_id
    audit(db, issue, actor_id, "issue:assign", "assigned", {"assignee_id": assignee_id})


def update_ticket(db, ticket: EngineeringTicket, actor_id: str, status: str,
                  assignee_id: str | None, blocked_reason: str | None):
    if status not in {"open", "in_progress", "blocked", "done", "needs_review"}:
        raise ValueError("Invalid ticket status")
    if assignee_id and db.scalar(select(Membership.id).where(
            Membership.organisation_id == ticket.organisation_id,
            Membership.user_id == assignee_id)) is None:
        raise ValueError("Assignee must belong to this organisation")
    if status == "blocked" and not (blocked_reason or "").strip():
        raise ValueError("Blocked tickets require a reason")
    if status == "done" and not prd_is_approved(db, db.get(PRDVersion, ticket.prd_version_id)):
        raise ValueError("Ticket scope requires current PRD approval")
    ticket.status = status
    ticket.assignee_id = assignee_id or ticket.assignee_id
    ticket.blocked_reason = blocked_reason.strip() if status == "blocked" else None
    issue = db.get(Issue, ticket.issue_id)
    audit(db, issue, actor_id, "ticket:update", status,
          {"ticket_id": ticket.id, "assignee_id": ticket.assignee_id})


def mark_deployed(db, proposal: EngineeringProposal, actor_id: str, reference: str):
    if proposal.pr_state != "merged" or proposal.merged_at is None:
        raise ValueError("Only a merged pull request can be marked deployed")
    if proposal.deployed_at is not None:
        raise ValueError("Deployment is already recorded")
    if not reference.strip():
        raise ValueError("A deployment reference is required")
    proposal.deployed_at = datetime.now(timezone.utc)
    proposal.deployment_reference = reference.strip()
    issue = db.get(Issue, proposal.issue_id)
    issue.status = "deployed"
    audit(db, issue, actor_id, "engineering:deployed", "recorded",
          {"proposal_id": proposal.id, "reference": proposal.deployment_reference})


def eligible_for_confirmation(db, issue: Issue) -> bool:
    if issue.classification == "bug":
        return db.scalar(select(EngineeringProposal.id).where(
            EngineeringProposal.issue_id == issue.id,
            EngineeringProposal.deployed_at.is_not(None))) is not None
    tickets = db.scalars(select(EngineeringTicket).where(EngineeringTicket.issue_id == issue.id)).all()
    return bool(tickets) and all(ticket.status == "done" for ticket in tickets)


def confirm_resolution(db, issue: Issue, actor_id: str):
    if actor_id != issue.created_by:
        raise ValueError("Only the requester can confirm resolution")
    if issue.status == "resolution_verified":
        raise ValueError("Resolution is already confirmed")
    if not eligible_for_confirmation(db, issue):
        raise ValueError("Delivery is not complete")
    issue.status = "resolution_verified"
    issue.confirmed_by = actor_id
    issue.confirmed_at = datetime.now(timezone.utc)
    audit(db, issue, actor_id, "issue:confirm_resolution", "verified", {})


def reopen_issue(db, issue: Issue, actor_id: str, reason: str):
    if not reason.strip():
        raise ValueError("A reason is required to reopen")
    if issue.status in {"open", "pending", "running", "waiting_for_user", "reopened"}:
        raise ValueError("Issue is already open")
    issue.status = "reopened"
    issue.confirmed_by = None
    issue.confirmed_at = None
    issue.reopened_at = datetime.now(timezone.utc)
    audit(db, issue, actor_id, "issue:reopen", "reopened", {"reason": reason.strip()})
