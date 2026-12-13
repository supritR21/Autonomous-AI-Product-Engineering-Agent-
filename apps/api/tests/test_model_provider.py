from types import SimpleNamespace
from typing import Literal

import pytest
from pydantic import BaseModel

from app import agent, engineering, model_provider, product
from app.workflow_tasks import failure_state


class Example(BaseModel):
    answer: str


def test_openai_structured_call_uses_low_cost_model_and_records_tokens(monkeypatch):
    calls = []
    records = []

    class FakeResponses:
        def parse(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(output_parsed=Example(answer="ok"),
                usage=SimpleNamespace(input_tokens=24, output_tokens=6))

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.delenv("OPENAI_FAST_MODEL", raising=False)
    monkeypatch.setattr(model_provider, "OpenAI", lambda **kwargs: SimpleNamespace(responses=FakeResponses()))
    monkeypatch.setattr(model_provider, "record_model_call", lambda *args, **kwargs: records.append((args, kwargs)))

    result = model_provider.openai_structured("Answer briefly", {"message": "Hi"}, Example,
        "classification", {"organisation_id": 1, "issue_id": "issue-1"}, max_tokens=80)

    assert result.answer == "ok"
    assert calls[0]["model"] == model_provider.DEFAULT_OPENAI_MODEL
    assert calls[0]["max_output_tokens"] == 80
    assert calls[0]["store"] is False
    assert calls[0]["text_format"] is Example
    assert calls[0]["reasoning"] == {"effort": "none"}
    assert records[0][1]["response"]["usage"] == {"inputTokens": 24, "outputTokens": 6}


def test_openai_requires_key_and_dispatches_without_bedrock(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        model_provider.openai_structured("Prompt", {}, Example, "test")
    decision = agent.Decision(category="bug", confidence=0.8, justification="Mismatch",
        evidence_message_ids=["m1"], needs_more_information=False, question=None)
    monkeypatch.setattr(agent, "openai_structured", lambda *args, **kwargs: decision)
    assert agent.decide({"conversation": [{"id": "m1", "content": "Mismatch"}]}).category == "bug"


def test_product_and_engineering_use_openai_model(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    monkeypatch.setattr(product, "openai_structured",
        lambda *args, **kwargs: Example(answer="product"))
    assert product.structured_json("Prompt", {}, Example, "product") == {"answer": "product"}

    proposal = engineering.Solution(summary="Fix the total", rationale="The total includes unpaid amounts",
        evidence_ids=["one", "two"], target_test="test_collection_policy", old="old", new="new")
    monkeypatch.setattr(engineering, "openai_structured", lambda *args, **kwargs: proposal)
    issue = SimpleNamespace(organisation_id=1, id="issue-1", title="Wrong total",
        description="Incorrect", root_cause="Unpaid amount included")
    assert engineering.generate_solution(issue, [], "source").summary == "Fix the total"


def test_exhausted_openai_quota_is_blocked():
    error = SimpleNamespace(status_code=429, code="insufficient_quota")
    status, message = failure_state(error)
    assert status == "blocked" and "quota" in message.lower()


def test_one_valid_json_object_can_be_recovered_from_stray_model_token():
    with pytest.raises(Exception) as caught:
        Example.model_validate_json('{"answer":"ok"}4')
    assert model_provider.recover_single_json(caught.value, Example) == Example(answer="ok")
    with pytest.raises(Exception) as second:
        Example.model_validate_json('{"answer":"ok"}{"answer":"different"}')
    assert model_provider.recover_single_json(second.value, Example) is None


def test_invalid_structured_output_regenerates_once_without_using_invalid_result(monkeypatch):
    attempts, records = [], []
    class FakeResponses:
        def parse(self, **kwargs):
            attempts.append(kwargs)
            if len(attempts) == 1:
                Example.model_validate_json('{"wrong":"field"}')
            return SimpleNamespace(status="completed", model="test-model",
                output_parsed=Example(answer="verified"), usage=SimpleNamespace(input_tokens=8, output_tokens=4))
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_FAST_MODEL", "test-model")
    monkeypatch.setattr(model_provider, "OpenAI", lambda **kwargs: SimpleNamespace(responses=FakeResponses()))
    monkeypatch.setattr(model_provider, "record_model_call", lambda *args, **kwargs: records.append(kwargs))
    result = model_provider.openai_structured("Respond", {}, Example, "investigation", {"run_id":"run-1"})
    assert result.answer == "verified"
    assert len(attempts) == 2
    assert isinstance(records[0]["error"], Exception)
    assert records[1]["response"]["usage"]["outputTokens"] == 4


def test_invalid_enum_stops_after_bounded_regeneration(monkeypatch):
    attempts = []
    class Choice(BaseModel):
        category: Literal["bug", "duplicate"]
    class FakeResponses:
        def parse(self, **kwargs):
            attempts.append(kwargs)
            Choice.model_validate({"category": "not_a_category"})
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(model_provider, "OpenAI", lambda **kwargs: SimpleNamespace(responses=FakeResponses()))
    monkeypatch.setattr(model_provider, "record_model_call", lambda *args, **kwargs: None)
    with pytest.raises(model_provider.StructuredOutputFailure) as caught:
        model_provider.openai_structured("Respond", {}, Choice, "classification")
    assert caught.value.category == "validation"
    assert caught.value.phase == "classification"
    assert caught.value.__cause__ is None
    assert len(attempts) == 2


@pytest.mark.parametrize(("status", "output", "category", "attempts"), [
    ("incomplete", [], "incomplete", 2),
    ("completed", [SimpleNamespace(content=[SimpleNamespace(type="refusal")])], "refusal", 1),
])
def test_incomplete_and_refused_responses_fail_explicitly(monkeypatch, status, output, category, attempts):
    calls = []
    class FakeResponses:
        def parse(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(status=status, output=output, output_parsed=None,
                usage=SimpleNamespace(input_tokens=2, output_tokens=1))
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(model_provider, "OpenAI", lambda **kwargs: SimpleNamespace(responses=FakeResponses()))
    monkeypatch.setattr(model_provider, "record_model_call", lambda *args, **kwargs: None)
    with pytest.raises(model_provider.StructuredOutputFailure) as caught:
        model_provider.openai_structured("Respond", {}, Example, "investigation")
    assert caught.value.category == category
    assert len(calls) == attempts
