from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import AuditEvent, Evidence, Issue, Membership, Organisation, ToolExecution
from app import tool_gateway


def test_gateway_permissions_allowlist_and_evidence(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "")
    monkeypatch.setenv("GITHUB_TOKEN", "")
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(tool_gateway, "SessionLocal", sessions)
    root = Path(__file__).resolve().parents[3] if len(Path(__file__).resolve().parents) > 3 else None
    source = root / "sandbox-app" / "backend" / "app" if root else Path("/approved-source")
    rules = root / "sandbox-app" / "business-rules" if root else Path("/approved-business-rules")
    monkeypatch.setenv("APPROVED_SOURCE_ROOT", str(source))
    monkeypatch.setenv("APPROVED_BUSINESS_RULES_ROOT", str(rules))
    issue_id = str(uuid4())
    with sessions.begin() as db:
        db.add_all([Organisation(id=1, name="One"), Organisation(id=2, name="Two")])
        db.add(Membership(organisation_id=1, user_id="reader", role="engineer"))
        db.add(Issue(id=issue_id, organisation_id=1, title="Wrong total", description="Please investigate",
                     status="open", created_by="reader"))
    denied = tool_gateway.execute_tool(issue_id, "outsider", "read_source_file", {"path": "services.py"})
    assert denied.error_code == "permission_denied"
    blocked = tool_gateway.execute_tool(issue_id, "reader", "inspect_api", {"endpoint": "/api/customers/1"})
    assert blocked.error_code == "endpoint_denied"
    traversal = tool_gateway.execute_tool(issue_id, "reader", "read_source_file", {"path": "../seed.py"})
    assert traversal.error_code == "invalid_path"
    source = tool_gateway.execute_tool(issue_id, "reader", "read_source_file", {"path": "services.py"})
    assert source.success and source.evidence_ids
    assert "collection_total" in source.data["content"]
    policy = tool_gateway.execute_tool(issue_id, "reader", "search_knowledge", {"query": "calling restriction"})
    assert policy.success and policy.data["documents"]
    with sessions() as db:
        assert len(db.scalars(select(ToolExecution)).all()) == 5
        assert len(db.scalars(select(Evidence)).all()) == 2
        assert len(db.scalars(select(AuditEvent)).all()) == 5


def test_redaction_preserves_dates_and_masks_contact():
    assert tool_gateway.redact("2026-12-12T05:00:00 +910000000001 user@example.test") == \
        "2026-12-12T05:00:00 [PHONE] [EMAIL]"
