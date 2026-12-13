from app.evaluations import cases, execute_case


def test_manifest_has_distinct_diverse_cases_and_five_scenarios():
    manifest = cases()
    assert len(manifest) >= 30
    assert len({item["id"] for item in manifest}) == len(manifest)
    assert {f"SCN-00{number}" for number in range(1, 6)} <= {item["id"] for item in manifest}
    assert len({item["category"] for item in manifest}) >= 10
    assert sum(item["runner"] == "live_classification" for item in manifest) >= 5


def test_model_cases_report_blocked_until_live_execution_is_requested():
    case = next(item for item in cases() if item["runner"] == "live_classification")
    status, actual, reason = execute_case(case)
    assert status == "blocked" and actual == {}
    assert reason == "Live model evaluation was not requested"


def test_evaluation_rejects_untrusted_test_paths():
    status, _, reason = execute_case({"runner": "pytest", "selector": "../secret.py"})
    assert status == "failed" and reason == "Invalid test selector"


def test_live_classification_records_actual_model_response_fields(monkeypatch):
    from app import agent
    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_FAST_MODEL", "test-model")
    monkeypatch.setattr(agent, "decide", lambda state: agent.Decision(
        category="bug", confidence=0.8, justification="The amount includes a pending payment",
        evidence_message_ids=["request"], needs_more_information=False, question=None))
    case = next(item for item in cases() if item["id"] == "CLS-001")
    status, actual, reason = execute_case(case, live_models=True)
    assert status == "passed" and reason is None
    assert actual["justification"] == "The amount includes a pending payment"
    assert actual["evidence_message_ids"] == ["request"]
    assert actual["model"] == "test-model"
