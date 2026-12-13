from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app import followups, lifecycle, observability
from app.workflow_tasks import failure_state
from app.database import Base
from app.models import (EngineeringProposal, FollowUp, Issue, Membership, Message,
                        ModelCall, Organisation)


def test_bedrock_account_denial_blocks_run_with_actionable_message():
    error = ClientError({"Error": {"Code": "ValidationException", "Message": "Operation not allowed"}}, "Converse")
    status, message = failure_state(error)
    assert status == "blocked"
    assert "Bedrock" in message and "account verification" in message
    assert failure_state(ValueError("Malformed model output"))[0] == "failed"


def sessions():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def issue_fixture(db, status="waiting_for_user"):
    issue = Issue(id=str(uuid4()), organisation_id=1, title="Wrong totals",
        description="Totals differ", status=status, classification="bug", created_by="requester")
    db.add(Organisation(id=1, name="Demo"))
    db.add_all([Membership(organisation_id=1, user_id="requester", role="business_user"),
                Membership(organisation_id=1, user_id="admin", role="admin")])
    db.add(issue)
    return issue


def test_followups_remind_escalate_and_close_without_duplicates():
    pool = sessions()
    now = datetime.now(timezone.utc)
    with pool.begin() as db:
        issue = issue_fixture(db)
        db.add(Message(id=str(uuid4()), issue_id=issue.id, sender_id="agent",
                       role="assistant", content="Which date?", created_at=now))
    with pool.begin() as db:
        assert followups.scan_followups(db, now)["created"] == 1
        assert followups.scan_followups(db, now)["created"] == 0
    for attempt in range(1, 4):
        with pool.begin() as db:
            result = followups.scan_followups(db, now + timedelta(hours=25 * attempt))
            assert result["sent"] == 1
            item = db.scalar(select(FollowUp))
            assert item.attempt_count == attempt
    with pool.begin() as db:
        item = db.scalar(select(FollowUp))
        assert item.status == "escalated"
        db.get(Issue, item.issue_id).status = "open"
    with pool.begin() as db:
        assert followups.scan_followups(db, now + timedelta(hours=80))["completed"] == 1
        assert db.scalar(select(FollowUp)).status == "completed"


def test_assignment_rejects_outside_organisation_and_records_owner():
    pool = sessions()
    with pool.begin() as db:
        issue = issue_fixture(db)
    with pool.begin() as db:
        issue = db.get(Issue, issue.id)
        with pytest.raises(ValueError, match="belong"):
            lifecycle.assign_issue(db, issue, "admin", "outsider")
        lifecycle.assign_issue(db, issue, "admin", "requester")
        assert issue.assignee_id == "requester"


def test_requester_cannot_confirm_before_deployment_and_can_reopen():
    pool = sessions()
    with pool.begin() as db:
        issue = issue_fixture(db, "merged")
        proposal = EngineeringProposal(id=str(uuid4()), organisation_id=1, issue_id=issue.id,
            repository="owner/repo", source_prefix="backend", base_ref="main", base_commit="abc",
            snapshot_hash="a" * 64, source_files={}, patch={}, patch_hash="b" * 64,
            evidence_ids=[], target_test="test_collection_policy", summary="Fix totals",
            rationale="Test", status="published", attempt_number=1, pr_state="merged",
            merged_at=datetime.now(timezone.utc))
        db.add(proposal)
    with pool.begin() as db:
        issue = db.get(Issue, issue.id)
        proposal = db.get(EngineeringProposal, proposal.id)
        with pytest.raises(ValueError, match="not complete"):
            lifecycle.confirm_resolution(db, issue, "requester")
        lifecycle.mark_deployed(db, proposal, "admin", "release-123")
        with pytest.raises(ValueError, match="requester"):
            lifecycle.confirm_resolution(db, issue, "admin")
        lifecycle.confirm_resolution(db, issue, "requester")
        assert issue.status == "resolution_verified"
        lifecycle.reopen_issue(db, issue, "requester", "The dashboard is still wrong")
        assert issue.status == "reopened"
        assert issue.confirmed_at is None


def test_pr_status_sync_distinguishes_open_merged_and_deployed(monkeypatch):
    pool = sessions()
    with pool.begin() as db:
        issue = issue_fixture(db, "pr_open")
        proposal = EngineeringProposal(id=str(uuid4()), organisation_id=1, issue_id=issue.id,
            repository="owner/repo", source_prefix="backend", base_ref="main", base_commit="abc",
            snapshot_hash="a" * 64, source_files={}, patch={}, patch_hash="b" * 64,
            evidence_ids=[], target_test="test_collection_policy", summary="Fix totals",
            rationale="Test", status="published", attempt_number=1,
            pr_url="https://github.com/owner/repo/pull/12", pr_state="open",
            branch="resolveai/approved-patch")
        db.add(proposal)
    monkeypatch.setattr(followups, "github_call", lambda *args, **kwargs: {
        "number": 12, "base": {"repo": {"full_name": "owner/repo"}, "ref": "main"},
        "head": {"ref": "resolveai/approved-patch"},
        "state": "closed", "merged_at": "2026-12-13T00:00:00Z"})
    with pool.begin() as db:
        proposal = db.get(EngineeringProposal, proposal.id)
        assert followups.sync_proposal_pr(db, proposal) == "merged"
        assert proposal.deployed_at is None
        assert db.get(Issue, issue.id).status == "merged"
    with pytest.raises(ValueError, match="approved repository"):
        followups.pr_number("owner/other", "https://github.com/owner/repo/pull/12")


def test_model_usage_records_tokens_without_inventing_cost(monkeypatch):
    pool = sessions()
    with pool.begin() as db:
        issue = issue_fixture(db)
    monkeypatch.setattr(observability, "SessionLocal", pool)
    monkeypatch.delenv("MODEL_INPUT_USD_PER_MILLION", raising=False)
    monkeypatch.delenv("MODEL_OUTPUT_USD_PER_MILLION", raising=False)
    observability.record_model_call({"organisation_id": 1, "issue_id": issue.id},
        "classification", "bedrock", "test-model", observability.started(),
        response={"usage": {"inputTokens": 50, "outputTokens": 10}})
    with pool() as db:
        call = db.scalar(select(ModelCall))
        assert call.input_tokens == 50 and call.output_tokens == 10
        assert call.estimated_cost_usd is None
        assert call.status == "success"
