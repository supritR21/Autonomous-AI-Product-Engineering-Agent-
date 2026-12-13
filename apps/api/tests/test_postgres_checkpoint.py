import os
from uuid import uuid4

import pytest


@pytest.mark.skipif(not os.getenv("DATABASE_URL", "").startswith("postgresql"), reason="PostgreSQL required")
def test_checkpoint_survives_graph_recreation(monkeypatch):
    from langgraph.checkpoint.postgres import PostgresSaver
    from langgraph.types import Command
    from app import agent

    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    config = {"configurable": {"thread_id": str(uuid4())}}
    monkeypatch.setattr(agent, "decide", lambda state: agent.Decision(
        category="enhancement", confidence=0.6, justification="Needs scope",
        evidence_message_ids=["first"], needs_more_information=True,
        question="Who is affected?"))
    with PostgresSaver.from_conn_string(url) as saver:
        saver.setup()
        graph = agent.build_graph(saver)
        first = graph.invoke({"issue_id": config["configurable"]["thread_id"], "organisation_id": 1,
                              "conversation": [{"id": "first", "role": "user", "content": "Make work faster"}]}, config)
        assert first["__interrupt__"]
    monkeypatch.setattr(agent, "decide", lambda state: agent.Decision(
        category="new_feature", confidence=0.8, justification="New workflow described",
        evidence_message_ids=["first", "reply"], needs_more_information=False,
        question=None))
    with PostgresSaver.from_conn_string(url) as saver:
        graph = agent.build_graph(saver)
        result = graph.invoke(Command(resume={"id": "reply", "role": "user", "content": "Collection agents"}), config)
        assert result["category"] == "new_feature"
        assert result["evidence_message_ids"] == ["first", "reply"]


@pytest.mark.skipif(not os.getenv("DATABASE_URL", "").startswith("postgresql"), reason="PostgreSQL required")
def test_only_one_active_run_per_issue():
    from sqlalchemy.exc import IntegrityError
    from app.database import SessionLocal
    from app.models import Issue, WorkflowRun

    issue_id = str(uuid4())
    with SessionLocal() as db:
        db.add(Issue(id=issue_id, organisation_id=1, title="Concurrency check", description="Test",
                     status="open", created_by="test"))
        db.flush()
        db.add(WorkflowRun(id=str(uuid4()), issue_id=issue_id, status="pending", thread_id=issue_id))
        db.flush()
        db.add(WorkflowRun(id=str(uuid4()), issue_id=issue_id, status="running", thread_id=issue_id))
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()


@pytest.mark.skipif(not os.getenv("DATABASE_URL", "").startswith("postgresql"), reason="PostgreSQL required")
def test_worker_question_and_resume_persisted(monkeypatch):
    from sqlalchemy import select
    from app import agent
    from app.database import SessionLocal
    from app.models import Classification, Issue, Message, WorkflowRun
    from app.workflow_tasks import execute_run

    issue_id, first_run, first_message = str(uuid4()), str(uuid4()), str(uuid4())
    with SessionLocal.begin() as db:
        db.add(Issue(id=issue_id, organisation_id=1, title="Ambiguous request",
                     description="Improve reporting", status="open", created_by="test"))
        db.add(Message(id=first_message, issue_id=issue_id, sender_id="test", role="user", content="Improve reporting"))
        db.add(WorkflowRun(id=first_run, issue_id=issue_id, status="pending", thread_id=issue_id))
    monkeypatch.setattr(agent, "decide", lambda state: agent.Decision(
        category="enhancement", confidence=0.6, justification="Scope is unclear",
        evidence_message_ids=[first_message], needs_more_information=True,
        question="Which report should change?"))
    execute_run.run(first_run)
    with SessionLocal() as db:
        assert db.get(WorkflowRun, first_run).status == "waiting_for_user"
        assert db.get(Issue, issue_id).status == "waiting_for_user"
        assert db.scalar(select(Message).where(Message.issue_id == issue_id, Message.role == "assistant")).content == "Which report should change?"
    reply_id, second_run = str(uuid4()), str(uuid4())
    with SessionLocal.begin() as db:
        db.add(Message(id=reply_id, issue_id=issue_id, sender_id="test", role="user", content="The weekly summary"))
        db.add(WorkflowRun(id=second_run, issue_id=issue_id, status="pending", thread_id=issue_id))
    monkeypatch.setattr(agent, "decide", lambda state: agent.Decision(
        category="bug", confidence=0.9, justification="Weekly summary is wrong",
        evidence_message_ids=[first_message, reply_id], needs_more_information=False,
        question=None))
    execute_run.run(second_run, {"id": reply_id, "role": "user", "content": "The weekly summary"})
    with SessionLocal() as db:
        assert db.get(WorkflowRun, second_run).status == "completed"
        assert db.get(Issue, issue_id).classification == "bug"
        assert len(db.scalars(select(Classification).where(Classification.issue_id == issue_id)).all()) == 2


@pytest.mark.skipif(not os.getenv("DATABASE_URL", "").startswith("postgresql"), reason="PostgreSQL required")
def test_completed_classification_survives_investigation_failure(monkeypatch):
    from sqlalchemy import select
    from app import agent, investigation
    from app.database import SessionLocal
    from app.model_provider import StructuredOutputFailure
    from app.models import Classification, Issue, Message, WorkflowRun
    from app.workflow_tasks import execute_run

    issue_id, run_id, message_id = str(uuid4()), str(uuid4()), str(uuid4())
    with SessionLocal.begin() as db:
        db.add(Issue(id=issue_id, organisation_id=1, title="Incorrect dashboard total",
                     description="Dashboard total does not match payments", status="open", created_by="test"))
        db.add(Message(id=message_id, issue_id=issue_id, sender_id="test", role="user",
                       content="Dashboard total does not match payments"))
        db.add(WorkflowRun(id=run_id, issue_id=issue_id, status="pending", thread_id=issue_id))
    monkeypatch.setenv("ENABLE_INVESTIGATION", "true")
    monkeypatch.setattr(agent, "decide", lambda state: agent.Decision(
        category="bug", confidence=0.9, justification="The reported total disagrees with payments",
        evidence_message_ids=[message_id], needs_more_information=False, question=None))
    monkeypatch.setattr(investigation, "plan_step", lambda state: (_ for _ in ()).throw(
        StructuredOutputFailure("validation")))

    with pytest.raises(StructuredOutputFailure):
        execute_run.run(run_id)
    with SessionLocal() as db:
        issue = db.get(Issue, issue_id)
        assert issue.status == "failed"
        assert issue.classification == "bug"
        assert db.get(WorkflowRun, run_id).status == "failed"
        decisions = db.scalars(select(Classification).where(Classification.issue_id == issue_id)).all()
        assert len(decisions) == 1
        assert decisions[0].evidence_ids == [message_id]
