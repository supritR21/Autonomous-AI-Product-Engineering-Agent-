from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from langgraph.checkpoint.memory import InMemorySaver

from app import agent, investigation, tool_gateway
from app.database import Base
from app.models import Evidence, Issue, Membership, Organisation, ToolExecution, WorkflowRun


def test_investigation_requires_independent_evidence_and_records_root_cause(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(investigation, "SessionLocal", sessions)
    monkeypatch.setattr(tool_gateway, "SessionLocal", sessions)
    issue_id, run_id = str(uuid4()), str(uuid4())
    with sessions.begin() as db:
        db.add(Organisation(id=1, name="Demo"))
        db.add(Membership(organisation_id=1, user_id="engineer", role="engineer"))
        db.add(Issue(id=issue_id, organisation_id=1, title="Total differs", description="Dashboard total",
                     status="open", created_by="engineer"))
        db.add(WorkflowRun(id=run_id, issue_id=issue_id, status="running", thread_id=issue_id))

    def fake_tool(name, args, org_id, current_issue, db):
        if name == "inspect_api":
            return tool_gateway.SourceResult({"collected_amount": "6500"}, "collectops_api", "/api/dashboard/collections")
        return tool_gateway.SourceResult({"documents": [{"content": "Only completed payments count"}]},
                                         "business_rules", "collections.md")

    monkeypatch.setattr(tool_gateway, "run_tool", fake_tool)

    def fake_plan(state):
        count = state.get("step_count", 0)
        if count == 0:
            return investigation.InvestigationStep(action="use_tool", tool_name="inspect_api",
                arguments_json='{"endpoint":"/api/dashboard/collections"}', hypothesis="Dashboard includes pending")
        if count == 1:
            return investigation.InvestigationStep(action="use_tool", tool_name="search_knowledge",
                arguments_json='{"query":"completed payments"}', hypothesis="Policy excludes pending")
        with sessions() as db:
            ids = [e.id for e in db.scalars(select(Evidence).where(Evidence.issue_id == issue_id))]
        return investigation.InvestigationStep(action="conclude", hypothesis="Pending payments are included",
            hypothesis_status="supported", evidence_ids=ids, root_cause="Dashboard sums pending payments",
            category="bug")

    monkeypatch.setattr(investigation, "plan_step", fake_plan)
    result = investigation.build_investigation_graph().invoke({"issue_id": issue_id, "organisation_id": 1,
        "actor_id": "engineer", "run_id": run_id, "conversation": [], "category": "bug"}, recursion_limit=15)
    assert result["investigation_status"] == "investigated"
    with sessions() as db:
        assert db.get(Issue, issue_id).root_cause == "Dashboard sums pending payments"
        assert len(db.scalars(select(Evidence)).all()) == 2

    monkeypatch.setattr(agent, "decide", lambda state: agent.Decision(
        category="bug", confidence=0.9, justification="Reported mismatch",
        evidence_message_ids=["message-1"], needs_more_information=False, question=None))
    next_run = str(uuid4())
    with sessions.begin() as db:
        db.add(WorkflowRun(id=next_run, issue_id=issue_id, status="running", thread_id=issue_id))
    parent = agent.build_graph(InMemorySaver(), enable_investigation=True)
    full = parent.invoke({"issue_id": issue_id, "organisation_id": 1, "actor_id": "engineer",
        "run_id": next_run, "conversation": [{"id": "message-1", "role": "user", "content": "Total differs"}]},
        config={"configurable": {"thread_id": issue_id}}, recursion_limit=30)
    assert full["category"] == "bug"
    assert full["investigation_status"] == "investigated"


def test_identical_tool_call_is_not_reexecuted_in_same_run(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(investigation, "SessionLocal", sessions)
    issue_id, run_id = str(uuid4()), str(uuid4())
    with sessions.begin() as db:
        db.add(Organisation(id=1, name="Repeat test"))
        db.add(Issue(id=issue_id, organisation_id=1, title="Wrong total",
                     description="Wrong total", status="open", created_by="engineer"))
        db.add(WorkflowRun(id=run_id, issue_id=issue_id, status="running", thread_id=issue_id))
        db.add(ToolExecution(id=str(uuid4()), organisation_id=1, issue_id=issue_id,
            run_id=run_id, actor_id="engineer", tool_name="inspect_api",
            arguments={"endpoint": "/api/dashboard/collections"}, result={},
            status="success", duration_ms=1))
    monkeypatch.setattr(investigation, "execute_tool", lambda *args, **kwargs: (_ for _ in ()).throw(
        AssertionError("duplicate tool call must not execute")))
    state = {"issue_id": issue_id, "organisation_id": 1, "actor_id": "engineer",
        "run_id": run_id, "plan": investigation.InvestigationStep(action="use_tool",
        tool_name="inspect_api", arguments_json='{"endpoint":"/api/dashboard/collections"}',
        hypothesis="Check total").model_dump()}
    result = investigation.use_tool(state)
    assert result["repeat_count"] == 1
    assert result["last_tool"]["error_code"] == "repeated_equivalent_call"
