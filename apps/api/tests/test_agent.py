from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app import agent


def test_graph_question_resume_and_reclassification(monkeypatch):
    answers = iter([
        agent.Decision(category="configuration_or_operational", confidence=0.55,
                       justification="The first report has too little detail", evidence_message_ids=["m1"],
                       needs_more_information=True, question="Which screen shows the difference?"),
        agent.Decision(category="bug", confidence=0.9,
                       justification="The requester identified a dashboard mismatch", evidence_message_ids=["m1", "m2"],
                       needs_more_information=False, question=None),
    ])
    monkeypatch.setattr(agent, "decide", lambda state: next(answers))
    graph = agent.build_graph(InMemorySaver())
    config = {"configurable": {"thread_id": "issue-1"}}
    initial = graph.invoke({"issue_id": "issue-1", "organisation_id": 1,
                            "conversation": [{"id": "m1", "role": "user", "content": "Numbers differ"}]}, config)
    assert initial["__interrupt__"]
    assert initial["__interrupt__"][0].value == {
        "type": "USER_INPUT_REQUIRED", "issue_id": "issue-1",
        "question": "Which screen shows the difference?"}
    assert graph.get_state(config).values["category"] == "configuration_or_operational"
    resumed = graph.invoke(Command(resume={"id": "m2", "role": "user", "content": "The dashboard total"}), config)
    assert resumed["category"] == "bug"
    assert resumed["evidence_message_ids"] == ["m1", "m2"]


def test_bedrock_decision_is_schema_validated(monkeypatch):
    import json
    import boto3

    calls = []
    class FakeClient:
        def converse(self, **kwargs):
            calls.append(kwargs)
            return {"output": {"message": {"content": [{"text": json.dumps({
                "category": "bug", "confidence": 0.83, "justification": "Reported mismatch",
                "evidence_message_ids": ["m1"], "needs_more_information": False, "question": None,
            })}]}}}
    monkeypatch.setattr(boto3, "client", lambda *args, **kwargs: FakeClient())
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")
    result = agent.decide_with_bedrock({"conversation": [{"id": "m1", "role": "user", "content": "Mismatch"}]})
    assert result.category == "bug"
    schema = json.loads(calls[0]["outputConfig"]["textFormat"]["structure"]["jsonSchema"]["schema"])
    assert schema["additionalProperties"] is False


def test_followup_reuses_existing_classification_without_calling_model(monkeypatch):
    monkeypatch.setattr(agent, "decide", lambda state: (_ for _ in ()).throw(
        AssertionError("follow-up must not restart classification")))
    result = agent.build_graph(InMemorySaver()).invoke({
        "issue_id": "issue-followup", "organisation_id": 1,
        "conversation": [{"id": "m1", "role": "user", "content": "More detail"}],
        "category": "bug", "confidence": 0.9, "justification": "Recorded assessment",
        "evidence_message_ids": ["m1"], "reuse_classification": True,
    }, {"configurable": {"thread_id": "issue-followup"}})
    assert result["category"] == "bug"
    assert result["workflow_status"] == "classified"


def test_duplicate_needs_a_cited_related_issue(monkeypatch):
    monkeypatch.setattr(agent, "decide", lambda state: agent.Decision(
        category="duplicate", confidence=0.9, justification="Similar wording",
        evidence_message_ids=["m1"], needs_more_information=False, question=None))
    import pytest
    with pytest.raises(ValueError, match="cited related issue"):
        agent.classify({"issue_id": "current", "organisation_id": 1,
            "conversation": [{"id": "m1", "role": "user", "content": "Wrong total"}],
            "related_issues": [{"id": "other", "title": "Wrong total"}]})


def test_interruption_payload_is_checked_instead_of_graph_state():
    from types import SimpleNamespace
    from app.workflow_tasks import interruption_question
    value = SimpleNamespace(value={"type": "USER_INPUT_REQUIRED",
        "issue_id": "issue-1", "question": "Which report?"})
    assert interruption_question({"__interrupt__": [value]}, "issue-1") == "Which report?"
    import pytest
    with pytest.raises(ValueError, match="another issue"):
        interruption_question({"__interrupt__": [value]}, "issue-2")


def test_nested_product_interrupt_exposes_valid_question(monkeypatch):
    from app import product
    from app.workflow_tasks import interruption_question
    monkeypatch.setattr(agent, "decide", lambda state: agent.Decision(
        category="new_feature", confidence=0.8, justification="New report requested",
        evidence_message_ids=["m1"], needs_more_information=False, question=None))
    monkeypatch.setattr(product, "analyze", lambda state: {
        "product_status": "gathering_requirements", "question": "Which agents need the report?"})
    graph = agent.build_graph(InMemorySaver(), enable_product=True)
    result = graph.invoke({"issue_id": "nested", "organisation_id": 1,
        "run_id": "run-1", "actor_id": "requester",
        "conversation": [{"id": "m1", "role": "user", "content": "Add a report"}],
        "related_issues": []}, {"configurable": {"thread_id": "nested"}})
    assert interruption_question(result, "nested") == "Which agents need the report?"


def test_assistant_outcome_message_is_idempotent_and_keeps_role():
    from datetime import datetime, timezone
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from app.database import Base
    from app.models import Issue, Message, Organisation, WorkflowRun
    from app.workflow_tasks import assistant_message, model_conversation
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Organisation(id=1, name="Message test"))
        db.add(Issue(id="issue-1", organisation_id=1, title="Test",
                     description="Test", status="open", created_by="requester"))
        db.add(WorkflowRun(id="run-1", issue_id="issue-1", status="running", thread_id="issue-1"))
        db.commit()
        assistant_message(db, "issue-1", "run-1", "outcome", "Recorded outcome")
        db.commit()
        assistant_message(db, "issue-1", "run-1", "outcome", "Recorded outcome")
        db.commit()
        messages = db.scalars(select(Message).where(Message.issue_id == "issue-1")).all()
        assert len(messages) == 1
        assert messages[0].role == "assistant"
        assert messages[0].content == "Recorded outcome"
        db.add(Message(id="user-1", issue_id="issue-1", sender_id="requester",
                       role="user", content="My original request",
                       created_at=datetime(2026, 1, 1, tzinfo=timezone.utc)))
        assistant_message(db, "issue-1", "run-1", "question", "Which report?")
        db.commit()
        context = model_conversation(db, "issue-1")
        assert [item["content"] for item in context] == ["My original request", "Which report?"]
