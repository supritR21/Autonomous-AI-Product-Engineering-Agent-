"""Restricted, single-purpose Python patch runner. It has no network or credentials."""
import difflib
import hashlib
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from threading import BoundedSemaphore
from xml.etree import ElementTree

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field


app = FastAPI(title="ResolveAI restricted runner")
capacity = BoundedSemaphore(1)
ALLOWED = re.compile(r"^app/[A-Za-z_][A-Za-z0-9_]*\.py$")
REQUIRED = {"app/__init__.py", "app/database.py", "app/models.py", "app/services.py"}


class Patch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    old: str = Field(min_length=1, max_length=12000)
    new: str = Field(max_length=12000)


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repository: str = Field(max_length=200)
    base_commit: str = Field(max_length=100)
    snapshot_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    patch_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    files: dict[str, str]
    patch: Patch
    target_test: str = Field(pattern=r"^test_[A-Za-z0-9_]+$")


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def digest(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def validate(request: RunRequest):
    if set(request.files) != REQUIRED or sum(len(v.encode()) for v in request.files.values()) > 100000:
        raise ValueError("Source snapshot must contain only approved CollectOps files")
    if any(not ALLOWED.fullmatch(path) for path in request.files):
        raise ValueError("Source path is not approved")
    if request.patch.path != "app/services.py":
        raise ValueError("Only CollectOps service calculations may be edited")
    if digest(request.files) != request.snapshot_hash:
        raise ValueError("Source snapshot hash mismatch")
    if digest(request.patch.model_dump()) != request.patch_hash:
        raise ValueError("Patch hash mismatch")
    original = request.files[request.patch.path]
    if original.count(request.patch.old) != 1:
        raise ValueError("Patch anchor must occur exactly once")


def run_tests(workspace: Path) -> dict:
    report = workspace / "test-results.xml"
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(workspace),
           "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
           "HOME": str(workspace), "TMPDIR": str(workspace)}
    process = subprocess.Popen([sys.executable, "-m", "pytest", "/trusted-tests", "-q",
                                "--junitxml", str(report)], cwd=workspace, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        return {"status": "timeout", "exit_code": None, "cases": {}, "output": "Test timeout"}
    cases = {}
    if report.is_file():
        for case in ElementTree.parse(report).iter("testcase"):
            failure = case.find("failure")
            error = case.find("error")
            cases[case.attrib.get("name", "")] = "failed" if failure is not None or error is not None else "passed"
    return {"status": "completed", "exit_code": process.returncode, "cases": cases,
            "output": (stdout + "\n" + stderr)[-8000:]}


def execute(request: RunRequest) -> dict:
    validate(request)
    with tempfile.TemporaryDirectory(prefix="resolveai-", dir="/tmp") as temporary:
        workspace = Path(temporary)
        for path, content in request.files.items():
            target = workspace / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        baseline = run_tests(workspace)
        original = request.files[request.patch.path]
        updated = original.replace(request.patch.old, request.patch.new, 1)
        (workspace / request.patch.path).write_text(updated, encoding="utf-8")
        patched = run_tests(workspace)
        diff = "".join(difflib.unified_diff(original.splitlines(keepends=True), updated.splitlines(keepends=True),
                                            fromfile="a/" + request.patch.path,
                                            tofile="b/" + request.patch.path))
        old_passes = {name for name, status in baseline["cases"].items() if status == "passed"}
        new_passes = {name for name, status in patched["cases"].items() if status == "passed"}
        target = request.target_test
        success = (baseline["status"] == patched["status"] == "completed"
                   and baseline["cases"].get(target) == "failed" and patched["cases"].get(target) == "passed"
                   and old_passes <= new_passes)
        return {"status": "passed" if success else "failed", "baseline": baseline, "patched": patched,
                "diff": diff[:30000], "patch_hash": request.patch_hash,
                "snapshot_hash": request.snapshot_hash, "changed_file": request.patch.path}


def authenticate(authorization: str | None):
    configured = os.getenv("SANDBOX_SERVICE_TOKEN", "")
    if not configured or not authorization or not secrets.compare_digest(authorization, f"Bearer {configured}"):
        raise HTTPException(401, "Runner token required")


@app.get("/health")
def health():
    return {"status": "ok", "execution_enabled": True}


@app.get("/capabilities")
def capabilities(authorization: str | None = Header(default=None)):
    authenticate(authorization)
    return {"execution_enabled": True, "allowed_path": "app/services.py", "test_timeout_seconds": 20}


@app.post("/run")
def run(request: RunRequest, authorization: str | None = Header(default=None)):
    authenticate(authorization)
    if not capacity.acquire(blocking=False):
        raise HTTPException(429, "Runner busy")
    try:
        try:
            return execute(request)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    finally:
        capacity.release()
