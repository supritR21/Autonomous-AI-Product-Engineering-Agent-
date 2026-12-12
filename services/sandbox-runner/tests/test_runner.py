import subprocess

import pytest

from app import main


def request():
    files = {"app/__init__.py": "", "app/database.py": "", "app/models.py": "",
             "app/services.py": "def value():\n    return 1\n"}
    patch = main.Patch(path="app/services.py", old="return 1", new="return 2")
    return main.RunRequest(repository="local_collectops_fixture", base_commit="local:test",
        snapshot_hash=main.digest(files), patch_hash=main.digest(patch.model_dump()),
        files=files, patch=patch, target_test="test_collection_policy")


def test_exact_patch_success_and_no_regressions(monkeypatch):
    outcomes = iter([
        {"status": "completed", "exit_code": 1,
         "cases": {"test_collection_policy": "failed", "test_calling_policy_boundary": "passed"}, "output": ""},
        {"status": "completed", "exit_code": 0,
         "cases": {"test_collection_policy": "passed", "test_calling_policy_boundary": "passed"}, "output": ""},
    ])
    monkeypatch.setattr(main, "run_tests", lambda workspace: next(outcomes))
    result = main.execute(request())
    assert result["status"] == "passed"
    assert "+    return 2" in result["diff"]


def test_rejects_path_and_hash_change():
    item = request()
    item.patch.path = "../secrets.py"
    with pytest.raises(ValueError, match="Only CollectOps"):
        main.validate(item)
    item = request()
    item.patch.new = "return 3"
    with pytest.raises(ValueError, match="Patch hash mismatch"):
        main.validate(item)


def test_test_failure_and_escalation_input(monkeypatch):
    outcomes = iter([
        {"status": "completed", "exit_code": 1, "cases": {"test_collection_policy": "failed"}, "output": ""},
        {"status": "completed", "exit_code": 1, "cases": {"test_collection_policy": "failed"}, "output": ""},
    ])
    monkeypatch.setattr(main, "run_tests", lambda workspace: next(outcomes))
    assert main.execute(request())["status"] == "failed"


def test_timeout(monkeypatch, tmp_path):
    class StuckProcess:
        pid = 100
        def communicate(self, timeout=None):
            if timeout:
                raise subprocess.TimeoutExpired(cmd="pytest", timeout=20)
            return "", ""
    monkeypatch.setattr(main.subprocess, "Popen", lambda *args, **kwargs: StuckProcess())
    monkeypatch.setattr(main.os, "killpg", lambda *args: None)
    assert main.run_tests(tmp_path)["status"] == "timeout"


def test_runner_authentication(monkeypatch):
    monkeypatch.setenv("SANDBOX_SERVICE_TOKEN", "test-only-token")
    with pytest.raises(main.HTTPException) as exc:
        main.authenticate("Bearer wrong")
    assert exc.value.status_code == 401
