import asyncio
import json
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import SessionLocal, get_db
from .models import (ActivityEvent, AuditEvent, Classification, EngineeringProposal, EngineeringTicket, Evidence,
                     Hypothesis, Issue, KnowledgeRecord, Membership, Message, Organisation,
                     PRDApproval, PRDVersion, RequirementConflict, StakeholderRequirement, WorkflowRun)
from .engineering import create_proposal, record_approval
from .engineering_tasks import execute_patch, publish_patch
from .knowledge import add_knowledge, search_knowledge
from .product import (PRDContent, approve_prd, create_tickets, make_prd_version,
                      sync_message_requirements)
from .security import ROLES, current_user, require_membership
from .tool_gateway import execute_tool
from .workflow_tasks import execute_run


app = FastAPI(title="ResolveAI API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])


class IssueIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=1, max_length=10000)


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=10000)


class ApprovalIn(BaseModel):
    decision: str
    repository: str
    source_prefix: str
    base_commit: str
    patch_hash: str


class RequirementIn(BaseModel):
    content: str = Field(min_length=3, max_length=10000)
    supersedes_id: str | None = None


class ConflictDecisionIn(BaseModel):
    decision: str = Field(min_length=5, max_length=5000)
    chosen_requirement_ids: list[str] = Field(min_length=1)


class PRDApprovalIn(BaseModel):
    decision: str
    content_hash: str


class KnowledgeIn(BaseModel):
    document_key: str = Field(min_length=2, max_length=200)
    kind: str
    title: str = Field(min_length=3, max_length=200)
    content: str = Field(min_length=5, max_length=30000)
    source_ref: str = Field(min_length=2, max_length=500)
    verified: bool = False
    valid_from: datetime | None = None
    valid_to: datetime | None = None


def issue_for_user(org_id: int, issue_id: str, user_id: str, db: Session) -> Issue:
    require_membership(org_id, ROLES, user_id, db)
    issue = db.scalar(select(Issue).where(Issue.id == issue_id, Issue.organisation_id == org_id))
    if issue is None:
        raise HTTPException(404, "Issue not found")
    return issue


def issue_detail(db: Session, issue: Issue) -> dict:
    messages = db.scalars(select(Message).where(Message.issue_id == issue.id).order_by(Message.created_at, Message.id)).all()
    history = db.scalars(select(Classification).where(Classification.issue_id == issue.id).order_by(Classification.created_at, Classification.id)).all()
    runs = db.scalars(select(WorkflowRun).where(WorkflowRun.issue_id == issue.id).order_by(WorkflowRun.started_at, WorkflowRun.id)).all()
    evidence = db.scalars(select(Evidence).where(Evidence.issue_id == issue.id).order_by(Evidence.collected_at, Evidence.id)).all()
    hypotheses = db.scalars(select(Hypothesis).where(Hypothesis.issue_id == issue.id).order_by(Hypothesis.created_at, Hypothesis.id)).all()
    proposals = db.scalars(select(EngineeringProposal).where(EngineeringProposal.issue_id == issue.id).order_by(EngineeringProposal.created_at, EngineeringProposal.id)).all()
    requirements = db.scalars(select(StakeholderRequirement).where(StakeholderRequirement.issue_id == issue.id)
                              .order_by(StakeholderRequirement.created_at, StakeholderRequirement.id)).all()
    conflicts = db.scalars(select(RequirementConflict).where(RequirementConflict.issue_id == issue.id)
                           .order_by(RequirementConflict.created_at, RequirementConflict.id)).all()
    prds = db.scalars(select(PRDVersion).where(PRDVersion.issue_id == issue.id)
                      .order_by(PRDVersion.version_number)).all()
    approvals = db.scalars(select(PRDApproval).where(PRDApproval.issue_id == issue.id)
                           .order_by(PRDApproval.created_at, PRDApproval.id)).all()
    tickets = db.scalars(select(EngineeringTicket).where(EngineeringTicket.issue_id == issue.id)
                         .order_by(EngineeringTicket.created_at, EngineeringTicket.id)).all()
    return {"id": issue.id, "organisation_id": issue.organisation_id, "title": issue.title,
            "description": issue.description, "status": issue.status, "classification": issue.classification,
            "root_cause": issue.root_cause,
            "messages": [{"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at.isoformat()} for m in messages],
            "classification_history": [{"id": c.id, "category": c.category, "confidence": c.confidence,
                                        "justification": c.justification, "evidence_message_ids": c.evidence_ids} for c in history],
            "runs": [{"id": r.id, "status": r.status, "error": r.error} for r in runs],
            "evidence": [{"id": e.id, "execution_id": e.execution_id, "source_type": e.source_type,
                          "source_ref": e.source_ref, "content": e.content,
                          "collected_at": e.collected_at.isoformat()} for e in evidence],
            "hypotheses": [{"id": h.id, "description": h.description, "status": h.status,
                            "evidence_ids": h.evidence_ids} for h in hypotheses],
            "engineering_proposals": [{"id": p.id, "parent_id": p.parent_id, "repository": p.repository,
                "source_prefix": p.source_prefix,
                "base_commit": p.base_commit, "patch_hash": p.patch_hash, "evidence_ids": p.evidence_ids,
                "target_test": p.target_test, "summary": p.summary, "rationale": p.rationale,
                "status": p.status, "attempt_number": p.attempt_number, "patch": p.patch,
                "diff": p.diff, "runner_result": p.runner_result, "branch": p.branch,
                "pr_url": p.pr_url, "error": p.error} for p in proposals],
            "requirements": [{"id": r.id, "stakeholder_id": r.stakeholder_id, "content": r.content,
                "source_message_id": r.source_message_id, "supersedes_id": r.supersedes_id} for r in requirements],
            "conflicts": [{"id": c.id, "requirement_ids": c.requirement_ids,
                "policy_record_ids": c.policy_record_ids, "explanation": c.explanation,
                "status": c.status, "decision": c.decision,
                "decision_requirement_ids": c.decision_requirement_ids, "decided_by": c.decided_by} for c in conflicts],
            "prd_versions": [{"id": p.id, "version_number": p.version_number,
                "content": p.content, "content_hash": p.content_hash, "requirement_ids": p.requirement_ids,
                "created_by": p.created_by, "created_at": p.created_at.isoformat()} for p in prds],
            "prd_approvals": [{"id": a.id, "prd_version_id": a.prd_version_id,
                "content_hash": a.content_hash, "decision": a.decision, "actor_id": a.actor_id} for a in approvals],
            "tickets": [{"id": t.id, "prd_version_id": t.prd_version_id, "title": t.title,
                "description": t.description, "acceptance_criteria": t.acceptance_criteria,
                "dependencies": t.dependencies, "requirement_ids": t.requirement_ids,
                "status": t.status} for t in tickets]}


def enqueue_or_block(run_id: str, issue_id: str, resume: dict | None = None):
    try:
        execute_run.delay(run_id, resume)
    except Exception as exc:
        with SessionLocal.begin() as db:
            run = db.get(WorkflowRun, run_id)
            run.status = "blocked"
            run.error = f"Queue unavailable: {type(exc).__name__}"
            issue = db.get(Issue, issue_id)
            issue.status = "blocked"
        raise HTTPException(503, "Workflow queue unavailable") from exc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/organisations")
def organisations(user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(select(Organisation, Membership).join(Membership).where(Membership.user_id == user_id)).all()
    return [{"id": org.id, "name": org.name, "role": membership.role} for org, membership in rows]


@app.get("/api/v1/organisations/{org_id}")
def organisation(org_id: int, user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, ROLES, user_id, db)
    org = db.get(Organisation, org_id)
    if org is None:
        raise HTTPException(404, "Organisation not found")
    return {"id": org.id, "name": org.name}


@app.get("/api/v1/organisations/{org_id}/admin")
def admin_area(org_id: int, user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    membership = require_membership(org_id, {"admin"}, user_id, db)
    return {"organisation_id": org_id, "role": membership.role}


@app.get("/api/v1/organisations/{org_id}/issues")
def list_issues(org_id: int, user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, ROLES, user_id, db)
    issues = db.scalars(select(Issue).where(Issue.organisation_id == org_id).order_by(Issue.created_at.desc())).all()
    return [{"id": issue.id, "title": issue.title, "status": issue.status,
             "classification": issue.classification} for issue in issues]


@app.post("/api/v1/organisations/{org_id}/issues", status_code=201)
def create_issue(org_id: int, body: IssueIn, user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, ROLES, user_id, db)
    issue_id, run_id = str(uuid4()), str(uuid4())
    now = datetime.now(timezone.utc)
    issue = Issue(id=issue_id, organisation_id=org_id, title=body.title, description=body.description,
                  status="open", created_by=user_id, created_at=now)
    db.add(issue)
    db.add(Message(id=str(uuid4()), issue_id=issue_id, sender_id=user_id, role="user",
                   content=body.description, created_at=now))
    db.add(WorkflowRun(id=run_id, issue_id=issue_id, status="pending", thread_id=issue_id))
    db.commit()
    enqueue_or_block(run_id, issue_id)
    return {"id": issue_id, "run_id": run_id, "status": "open"}


@app.get("/api/v1/organisations/{org_id}/issues/{issue_id}")
def get_issue(org_id: int, issue_id: str, user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    issue = issue_for_user(org_id, issue_id, user_id, db)
    return issue_detail(db, issue)


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/messages", status_code=201)
def add_message(org_id: int, issue_id: str, body: MessageIn,
                user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    issue = issue_for_user(org_id, issue_id, user_id, db)
    active = db.scalar(select(WorkflowRun).where(WorkflowRun.issue_id == issue_id,
        WorkflowRun.status.in_(["pending", "running"])))
    if active is not None:
        raise HTTPException(409, "A workflow run is already active")
    message_id, run_id = str(uuid4()), str(uuid4())
    resume = {"id": message_id, "role": "user", "content": body.content} if issue.status == "waiting_for_user" else None
    db.add(Message(id=message_id, issue_id=issue_id, sender_id=user_id, role="user", content=body.content))
    db.add(WorkflowRun(id=run_id, issue_id=issue_id, status="pending", thread_id=issue_id))
    issue.status = "open"
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A workflow run is already active") from exc
    enqueue_or_block(run_id, issue_id, resume)
    return {"id": message_id, "run_id": run_id}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/runs/{run_id}/retry")
def retry_run(org_id: int, issue_id: str, run_id: str,
              user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    issue = issue_for_user(org_id, issue_id, user_id, db)
    run = db.scalar(select(WorkflowRun).where(WorkflowRun.id == run_id, WorkflowRun.issue_id == issue_id))
    if run is None:
        raise HTTPException(404, "Run not found")
    if run.status not in {"blocked", "failed"}:
        raise HTTPException(409, "Only blocked or failed runs can be retried")
    if db.scalar(select(WorkflowRun.id).where(WorkflowRun.issue_id == issue_id,
                 WorkflowRun.status.in_(["pending", "running"]))) is not None:
        raise HTTPException(409, "A workflow run is already active")
    run.status = "pending"
    run.error = None
    issue.status = "open"
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A workflow run is already active") from exc
    enqueue_or_block(run_id, issue_id)
    return {"run_id": run_id, "status": "pending"}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/tools/{tool_name}")
def run_read_tool(org_id: int, issue_id: str, tool_name: str, arguments: dict,
                  user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    issue_for_user(org_id, issue_id, user_id, db)
    return execute_tool(issue_id, user_id, tool_name, arguments)


def engineering_for_user(org_id: int, issue_id: str, proposal_id: str, user_id: str, db: Session):
    require_membership(org_id, {"engineer", "admin"}, user_id, db)
    proposal = db.scalar(select(EngineeringProposal).where(EngineeringProposal.id == proposal_id,
        EngineeringProposal.issue_id == issue_id, EngineeringProposal.organisation_id == org_id))
    if proposal is None:
        raise HTTPException(404, "Engineering proposal not found")
    return proposal


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/engineering/proposals", status_code=201)
def propose_code_fix(org_id: int, issue_id: str, user_id: str = Depends(current_user),
                     db: Session = Depends(get_db)):
    require_membership(org_id, {"engineer", "admin"}, user_id, db)
    issue = issue_for_user(org_id, issue_id, user_id, db)
    try:
        proposal = create_proposal(db, issue)
        db.commit()
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(503, f"Solution generation unavailable: {type(exc).__name__}") from exc
    return {"id": proposal.id, "status": proposal.status}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/engineering/proposals/{proposal_id}/revise", status_code=201)
def revise_code_fix(org_id: int, issue_id: str, proposal_id: str,
                    user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    parent = engineering_for_user(org_id, issue_id, proposal_id, user_id, db)
    if parent.status != "needs_reinvestigation" or parent.attempt_number >= 2:
        raise HTTPException(409, "No revision is available")
    issue = issue_for_user(org_id, issue_id, user_id, db)
    try:
        from .investigation import build_investigation_graph
        prior_evidence_ids = set(db.scalars(select(Evidence.id).where(Evidence.issue_id == issue_id)))
        latest_run = db.scalar(select(WorkflowRun).where(WorkflowRun.issue_id == issue_id)
                               .order_by(WorkflowRun.started_at.desc(), WorkflowRun.id.desc()))
        if latest_run is None:
            raise ValueError("No investigation run is available")
        conversation = [{"id": m.id, "role": m.role, "content": m.content} for m in db.scalars(
            select(Message).where(Message.issue_id == issue_id).order_by(Message.created_at, Message.id))]
        result = build_investigation_graph().invoke({"issue_id": issue_id, "organisation_id": org_id,
            "actor_id": user_id, "run_id": latest_run.id, "conversation": conversation,
            "category": issue.classification, "last_tool": {"previous_patch_result": parent.runner_result}},
            recursion_limit=30)
        db.expire_all()
        fresh_evidence_ids = set(db.scalars(select(Evidence.id).where(Evidence.issue_id == issue_id))) - prior_evidence_ids
        if not fresh_evidence_ids:
            raise ValueError("Reinvestigation must collect fresh evidence after a failed patch")
        if result.get("investigation_status") != "investigated" or result.get("category") != "bug":
            raise ValueError("Reinvestigation did not confirm a code bug")
        db.refresh(issue)
        proposal = create_proposal(db, issue, parent)
        db.commit()
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(503, f"Reinvestigation unavailable: {type(exc).__name__}") from exc
    return {"id": proposal.id, "status": proposal.status}


def approve_engineering(org_id: int, issue_id: str, proposal_id: str, body: ApprovalIn,
                        stage: str, user_id: str, db: Session):
    proposal = engineering_for_user(org_id, issue_id, proposal_id, user_id, db)
    if (body.repository, body.source_prefix, body.base_commit, body.patch_hash) != (
            proposal.repository, proposal.source_prefix, proposal.base_commit, proposal.patch_hash):
        raise HTTPException(409, "Approval does not match the exact repository, source path, base commit and patch")
    try:
        record_approval(db, proposal, user_id, stage, body.decision)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc)) from exc
    return {"id": proposal.id, "status": proposal.status}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/engineering/proposals/{proposal_id}/approve-modification")
def approve_modification(org_id: int, issue_id: str, proposal_id: str, body: ApprovalIn,
                         user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    return approve_engineering(org_id, issue_id, proposal_id, body, "modify", user_id, db)


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/engineering/proposals/{proposal_id}/execute")
def execute_approved_patch(org_id: int, issue_id: str, proposal_id: str,
                           user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    proposal = engineering_for_user(org_id, issue_id, proposal_id, user_id, db)
    if proposal.status != "modification_approved":
        raise HTTPException(409, "Modification approval is required")
    try:
        execute_patch.delay(proposal.id)
    except Exception as exc:
        raise HTTPException(503, "Engineering queue unavailable") from exc
    return {"id": proposal.id, "status": "queued"}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/engineering/proposals/{proposal_id}/approve-publication")
def approve_publication(org_id: int, issue_id: str, proposal_id: str, body: ApprovalIn,
                        user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    return approve_engineering(org_id, issue_id, proposal_id, body, "publish", user_id, db)


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/engineering/proposals/{proposal_id}/publish")
def publish_approved_patch(org_id: int, issue_id: str, proposal_id: str,
                           user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    proposal = engineering_for_user(org_id, issue_id, proposal_id, user_id, db)
    if proposal.status not in {"publish_approved", "publish_failed"}:
        raise HTTPException(409, "Publication approval is required")
    try:
        publish_patch.delay(proposal.id)
    except Exception as exc:
        raise HTTPException(503, "Engineering queue unavailable") from exc
    return {"id": proposal.id, "status": "queued"}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/requirements", status_code=201)
def add_requirement(org_id: int, issue_id: str, body: RequirementIn,
                    user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    issue = issue_for_user(org_id, issue_id, user_id, db)
    if body.supersedes_id:
        previous = db.scalar(select(StakeholderRequirement).where(
            StakeholderRequirement.id == body.supersedes_id,
            StakeholderRequirement.issue_id == issue_id))
        if previous is None:
            raise HTTPException(404, "Requirement to supersede not found")
    record = StakeholderRequirement(id=str(uuid4()), organisation_id=org_id, issue_id=issue_id,
        stakeholder_id=user_id, source_message_id=None, content=body.content,
        supersedes_id=body.supersedes_id, created_at=datetime.now(timezone.utc))
    db.add(record)
    for ticket in db.scalars(select(EngineeringTicket).where(
            EngineeringTicket.issue_id == issue_id,
            EngineeringTicket.status != "needs_review")):
        ticket.status = "needs_review"
    db.commit()
    return {"id": record.id, "content": record.content}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/conflicts/{conflict_id}/decide")
def decide_conflict(org_id: int, issue_id: str, conflict_id: str, body: ConflictDecisionIn,
                    user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, {"product_manager", "admin"}, user_id, db)
    issue_for_user(org_id, issue_id, user_id, db)
    conflict = db.scalar(select(RequirementConflict).where(RequirementConflict.id == conflict_id,
        RequirementConflict.issue_id == issue_id, RequirementConflict.organisation_id == org_id))
    if conflict is None:
        raise HTTPException(404, "Conflict not found")
    if conflict.status != "pending":
        raise HTTPException(409, "Decision is already recorded")
    if any(item not in conflict.requirement_ids for item in body.chosen_requirement_ids):
        raise HTTPException(422, "Decision cites an unrelated requirement")
    conflict.status = "resolved"
    conflict.decision = body.decision
    conflict.decision_requirement_ids = list(dict.fromkeys(body.chosen_requirement_ids))
    conflict.decided_by = user_id
    conflict.decided_at = datetime.now(timezone.utc)
    db.add(AuditEvent(organisation_id=org_id, issue_id=issue_id, actor_id=user_id,
        action="requirements:conflict_decision", outcome="resolved",
        details={"conflict_id": conflict.id, "chosen_requirement_ids": conflict.decision_requirement_ids}))
    db.commit()
    return {"id": conflict.id, "status": conflict.status}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/product/restart")
def restart_product_work(org_id: int, issue_id: str,
                         user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, {"product_manager", "admin"}, user_id, db)
    issue = issue_for_user(org_id, issue_id, user_id, db)
    if issue.classification not in {"new_feature", "enhancement"}:
        raise HTTPException(409, "Product work requires a feature or enhancement")
    if db.scalar(select(RequirementConflict.id).where(RequirementConflict.issue_id == issue_id,
                 RequirementConflict.status == "pending")) is not None:
        raise HTTPException(409, "Resolve requirement conflicts first")
    if db.scalar(select(WorkflowRun.id).where(WorkflowRun.issue_id == issue_id,
                 WorkflowRun.status.in_(["pending", "running"]))) is not None:
        raise HTTPException(409, "A workflow run is already active")
    run_id = str(uuid4())
    db.add(WorkflowRun(id=run_id, issue_id=issue_id, status="pending", thread_id=issue_id))
    issue.status = "open"
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A workflow run is already active") from exc
    enqueue_or_block(run_id, issue_id)
    return {"run_id": run_id, "status": "pending"}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/prd-versions", status_code=201)
def edit_prd(org_id: int, issue_id: str, body: PRDContent,
             user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, {"product_manager", "admin"}, user_id, db)
    issue = issue_for_user(org_id, issue_id, user_id, db)
    sync_message_requirements(db, issue)
    try:
        version = make_prd_version(db, issue, body.model_dump(), user_id)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc)) from exc
    return {"id": version.id, "version_number": version.version_number,
            "content_hash": version.content_hash}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/prd-versions/{version_id}/approve")
def review_prd(org_id: int, issue_id: str, version_id: str, body: PRDApprovalIn,
               user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, {"product_manager", "admin"}, user_id, db)
    issue = issue_for_user(org_id, issue_id, user_id, db)
    sync_message_requirements(db, issue)
    version = db.scalar(select(PRDVersion).where(PRDVersion.id == version_id,
        PRDVersion.issue_id == issue_id, PRDVersion.organisation_id == org_id))
    if version is None:
        raise HTTPException(404, "PRD version not found")
    if body.content_hash != version.content_hash:
        raise HTTPException(409, "Approval does not match this PRD version")
    try:
        approve_prd(db, version, user_id, body.decision)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc)) from exc
    return {"id": version.id, "decision": body.decision}


@app.post("/api/v1/organisations/{org_id}/issues/{issue_id}/prd-versions/{version_id}/tickets", status_code=201)
def generate_tickets(org_id: int, issue_id: str, version_id: str,
                     user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, {"product_manager", "admin"}, user_id, db)
    issue = issue_for_user(org_id, issue_id, user_id, db)
    sync_message_requirements(db, issue)
    version = db.scalar(select(PRDVersion).where(PRDVersion.id == version_id,
        PRDVersion.issue_id == issue_id, PRDVersion.organisation_id == org_id))
    if version is None:
        raise HTTPException(404, "PRD version not found")
    try:
        tickets = create_tickets(db, version)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(503, f"Ticket generation unavailable: {type(exc).__name__}") from exc
    return {"ids": [ticket.id for ticket in tickets]}


@app.get("/api/v1/organisations/{org_id}/tickets")
def ticket_board(org_id: int, user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, ROLES, user_id, db)
    tickets = db.scalars(select(EngineeringTicket).where(EngineeringTicket.organisation_id == org_id)
                         .order_by(EngineeringTicket.created_at.desc())).all()
    return [{"id": t.id, "issue_id": t.issue_id, "title": t.title,
             "description": t.description, "status": t.status,
             "acceptance_criteria": t.acceptance_criteria, "dependencies": t.dependencies,
             "requirement_ids": t.requirement_ids, "prd_version_id": t.prd_version_id} for t in tickets]


@app.get("/api/v1/organisations/{org_id}/knowledge")
def knowledge_search(org_id: int, query: str, include_unverified: bool = False,
                     user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    membership = require_membership(org_id, ROLES, user_id, db)
    if include_unverified and membership.role not in {"product_manager", "admin"}:
        raise HTTPException(403, "Unverified knowledge requires product review access")
    try:
        return search_knowledge(db, org_id, query, include_unverified=include_unverified)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/v1/organisations/{org_id}/knowledge", status_code=201)
def knowledge_add(org_id: int, body: KnowledgeIn,
                  user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    require_membership(org_id, {"product_manager", "admin"}, user_id, db)
    try:
        record = add_knowledge(db, org_id, user_id, body.document_key, body.kind,
            body.title, body.content, body.source_ref, body.verified,
            body.valid_from, body.valid_to, authority="human")
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    return {"id": record.id, "version_number": record.version_number,
            "verification_status": record.verification_status}


@app.get("/api/v1/organisations/{org_id}/issues/{issue_id}/events")
async def events(org_id: int, issue_id: str, after: int = 0,
                 user_id: str = Depends(current_user), db: Session = Depends(get_db)):
    issue_for_user(org_id, issue_id, user_id, db)

    def load_events(cursor: int):
        with SessionLocal() as session:
            return session.scalars(select(ActivityEvent).where(ActivityEvent.issue_id == issue_id,
                ActivityEvent.id > cursor).order_by(ActivityEvent.id).limit(100)).all()

    async def stream():
        cursor = after
        for _ in range(120):
            rows = await asyncio.to_thread(load_events, cursor)
            for row in rows:
                cursor = row.id
                yield f"id: {row.id}\nevent: {row.kind}\ndata: {json.dumps(row.payload)}\n\n"
            if not rows:
                yield ": keepalive\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
