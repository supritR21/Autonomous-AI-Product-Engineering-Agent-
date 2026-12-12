import base64
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import engineering, engineering_tasks
from app.database import Base
from app.models import EngineeringProposal, Evidence, Issue, Organisation


def setup_proposal(monkeypatch, attempt=1):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(engineering_tasks, "SessionLocal", sessions)
    files = {"app/__init__.py": "", "app/database.py": "", "app/models.py": "",
             "app/services.py": "def value():\n    return 1\n"}
    patch = {"path": "app/services.py", "old": "return 1", "new": "return 2"}
    issue_id, proposal_id = str(uuid4()), str(uuid4())
    with sessions.begin() as db:
        db.add(Organisation(id=1, name="Demo"))
        db.add(Issue(id=issue_id, organisation_id=1, title="Wrong total", description="Wrong total",
                     status="investigated", classification="bug", root_cause="Calculation wrong",
                     created_by="human"))
        db.add(EngineeringProposal(id=proposal_id, organisation_id=1, issue_id=issue_id,
            repository="local_collectops_fixture", source_prefix="", base_ref="local", base_commit="local:test",
            snapshot_hash=engineering.digest(files), source_files=files, patch=patch,
            patch_hash=engineering.digest(patch), evidence_ids=["a", "b"], target_test="test_collection_policy",
            summary="Fix calculation", rationale="Evidence shows a bad total", status="awaiting_modification_approval",
            attempt_number=attempt))
    return sessions, proposal_id


def test_rejected_approval_prevents_execution(monkeypatch):
    sessions, proposal_id = setup_proposal(monkeypatch)
    with sessions.begin() as db:
        proposal = db.get(EngineeringProposal, proposal_id)
        engineering.record_approval(db, proposal, "reviewer", "modify", "rejected")
    with pytest.raises(ValueError, match="approval"):
        engineering_tasks.execute_patch.run(proposal_id)
    with sessions() as db:
        assert db.get(EngineeringProposal, proposal_id).status == "rejected"


def test_generated_proposal_uses_cited_independent_evidence(monkeypatch):
    sessions, proposal_id = setup_proposal(monkeypatch)
    files = {"app/__init__.py": "", "app/database.py": "", "app/models.py": "",
             "app/services.py": "def value():\n    return 1\n"}
    monkeypatch.setattr(engineering, "repository_snapshot", lambda: (
        "local_collectops_fixture", "", "local", "local:test", files, engineering.digest(files)))
    monkeypatch.setattr(engineering, "generate_solution", lambda issue, evidence, source, feedback=None:
        engineering.Solution(summary="Fix the wrong calculation", rationale="Policy and API disagree on total",
            evidence_ids=["e1", "e2"], target_test="test_collection_policy",
            old="return 1", new="return 2"))
    with sessions.begin() as db:
        issue = db.get(EngineeringProposal, proposal_id)
        db.add(Evidence(id="e1", organisation_id=1, issue_id=issue.issue_id, execution_id=str(uuid4()),
                        source_type="collectops_api", source_ref="dashboard", content={"total": "4000"}))
        db.add(Evidence(id="e2", organisation_id=1, issue_id=issue.issue_id, execution_id=str(uuid4()),
                        source_type="business_rules", source_ref="policy", content={"completed_only": True}))
    with sessions.begin() as db:
        issue = db.get(Issue, db.get(EngineeringProposal, proposal_id).issue_id)
        new_proposal = engineering.create_proposal(db, issue)
        assert new_proposal.evidence_ids == ["e1", "e2"]
        assert new_proposal.status == "awaiting_modification_approval"


def test_exact_approval_and_passing_runner(monkeypatch):
    sessions, proposal_id = setup_proposal(monkeypatch)
    with sessions.begin() as db:
        proposal = db.get(EngineeringProposal, proposal_id)
        engineering.record_approval(db, proposal, "reviewer", "modify", "approved")
        assert engineering.approval_is_current(db, proposal, "modify")
        proposal.patch_hash = "0" * 64
        assert not engineering.approval_is_current(db, proposal, "modify")
        proposal.patch_hash = engineering.digest(proposal.patch)
        proposal.source_prefix = "different/path"
        assert not engineering.approval_is_current(db, proposal, "modify")
        proposal.source_prefix = ""
    result = {"status": "passed", "patch_hash": engineering.digest({"path": "app/services.py",
              "old": "return 1", "new": "return 2"}),
              "snapshot_hash": engineering.digest({"app/__init__.py": "", "app/database.py": "",
                "app/models.py": "", "app/services.py": "def value():\n    return 1\n"}),
              "diff": "approved diff", "baseline": {"cases": {"test_collection_policy": "failed"}},
              "patched": {"cases": {"test_collection_policy": "passed"}}}
    class FakeClient:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, *args, **kwargs):
            class Response:
                def raise_for_status(self): pass
                def json(self): return result
            return Response()
    monkeypatch.setattr(engineering_tasks.httpx, "Client", FakeClient)
    monkeypatch.setenv("SANDBOX_SERVICE_TOKEN", "test-token")
    engineering_tasks.execute_patch.run(proposal_id)
    with sessions() as db:
        proposal = db.get(EngineeringProposal, proposal_id)
        assert proposal.status == "ready_to_publish"
        assert proposal.diff == "approved diff"


@pytest.mark.parametrize("attempt,expected", [(1, "needs_reinvestigation"), (2, "escalated")])
def test_failed_runner_escalates_after_bounded_attempts(monkeypatch, attempt, expected):
    sessions, proposal_id = setup_proposal(monkeypatch, attempt)
    with sessions.begin() as db:
        engineering.record_approval(db, db.get(EngineeringProposal, proposal_id), "reviewer", "modify", "approved")
    class FakeClient:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, *args, **kwargs):
            body = kwargs["json"]
            class Response:
                def raise_for_status(self): pass
                def json(self): return {"status": "failed", "patch_hash": body["patch_hash"],
                                        "snapshot_hash": body["snapshot_hash"],
                                        "baseline": {"cases": {}}, "patched": {"cases": {}}}
            return Response()
    monkeypatch.setattr(engineering_tasks.httpx, "Client", FakeClient)
    monkeypatch.setenv("SANDBOX_SERVICE_TOKEN", "test-token")
    engineering_tasks.execute_patch.run(proposal_id)
    with sessions() as db:
        assert db.get(EngineeringProposal, proposal_id).status == expected


def test_existing_pull_request_is_idempotent_and_exact(monkeypatch):
    sessions, proposal_id = setup_proposal(monkeypatch)
    with sessions() as db:
        proposal = db.get(EngineeringProposal, proposal_id)
        proposal.repository = "owner/collectops"
        proposal.source_prefix = "sandbox-app/backend"
        proposal.base_ref = "main"
        proposal.base_commit = "a" * 40
        calls = []
        def fake_call(method, repository, endpoint, body=None, params=None, allow_404=False):
            calls.append((method, endpoint))
            if endpoint.startswith("/git/ref/"):
                return {"object": {"sha": "a" * 40}}
            if endpoint == "/pulls":
                return [{"html_url": "https://github.com/owner/collectops/pull/1"}]
            if endpoint.startswith("/contents/"):
                return {"content": base64.b64encode(b"def value():\n    return 2\n").decode()}
            raise AssertionError(endpoint)
        monkeypatch.setattr(engineering_tasks, "github_call", fake_call)
        monkeypatch.setenv("GITHUB_REPOSITORY", "owner/collectops")
        monkeypatch.setenv("GITHUB_TOKEN", "test-token")
        branch, url = engineering_tasks.publish_exact_patch(proposal)
        assert branch.startswith("resolveai/") and url.endswith("/1")
        assert all(method == "GET" for method, _ in calls)


def test_publication_requires_second_approval_and_is_idempotent(monkeypatch):
    sessions, proposal_id = setup_proposal(monkeypatch)
    with sessions.begin() as db:
        proposal = db.get(EngineeringProposal, proposal_id)
        proposal.status = "ready_to_publish"
        proposal.runner_result = {"status": "passed"}
    with pytest.raises(ValueError, match="publication approval"):
        engineering_tasks.publish_patch.run(proposal_id)
    with sessions.begin() as db:
        engineering.record_approval(db, db.get(EngineeringProposal, proposal_id),
                                    "reviewer", "publish", "approved")
    calls = []
    def fake_publish(proposal):
        calls.append(proposal.id)
        return "resolveai/branch", "https://github.com/owner/collectops/pull/1"
    monkeypatch.setattr(engineering_tasks, "publish_exact_patch", fake_publish)
    assert engineering_tasks.publish_patch.run(proposal_id).endswith("/1")
    assert engineering_tasks.publish_patch.run(proposal_id).endswith("/1")
    assert calls == [proposal_id]


def test_duplicate_queued_jobs_do_not_rerun_runner_or_publisher(monkeypatch):
    sessions, proposal_id = setup_proposal(monkeypatch)
    with sessions.begin() as db:
        proposal = db.get(EngineeringProposal, proposal_id)
        engineering.record_approval(db, proposal, "reviewer", "modify", "approved")
        proposal.status = "testing"
    class ForbiddenClient:
        def __init__(self, **kwargs):
            raise AssertionError("Duplicate task called the runner")
    monkeypatch.setattr(engineering_tasks.httpx, "Client", ForbiddenClient)
    assert engineering_tasks.execute_patch.run(proposal_id) is None
    with sessions.begin() as db:
        proposal = db.get(EngineeringProposal, proposal_id)
        proposal.status = "publishing"
        proposal.runner_result = {"status": "passed"}
    monkeypatch.setattr(engineering_tasks, "publish_exact_patch",
                        lambda proposal: (_ for _ in ()).throw(AssertionError("Duplicate task published")))
    assert engineering_tasks.publish_patch.run(proposal_id) is None
    with sessions() as db:
        assert db.get(EngineeringProposal, proposal_id).status == "publishing"
