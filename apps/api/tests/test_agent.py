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
