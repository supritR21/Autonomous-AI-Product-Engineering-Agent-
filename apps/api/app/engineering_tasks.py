"""Sandbox verification and idempotent GitHub publication tasks."""
import base64
import os
import re
from urllib.parse import quote

import httpx
from sqlalchemy import select

from .database import SessionLocal
from .engineering import approval_is_current, digest
from .models import AuditEvent, EngineeringProposal, Issue
from .worker import celery_app


def audit(db, proposal: EngineeringProposal, action: str, outcome: str, details: dict):
    db.add(AuditEvent(organisation_id=proposal.organisation_id, issue_id=proposal.issue_id,
                      actor_id="agent", action=action, outcome=outcome,
                      details={"proposal_id": proposal.id, **details}))


@celery_app.task(max_retries=0)
def execute_patch(proposal_id: str):
    with SessionLocal.begin() as db:
        proposal = db.scalar(select(EngineeringProposal).where(
            EngineeringProposal.id == proposal_id).with_for_update())
        if proposal is None:
            raise ValueError("Unknown engineering proposal")
        if proposal.status in {"testing", "ready_to_publish", "publish_approved", "published"}:
            return
        if proposal.status != "modification_approved" or not approval_is_current(db, proposal, "modify"):
            raise ValueError("Current modification approval is required")
        proposal.status = "testing"
        payload = {"repository": proposal.repository, "base_commit": proposal.base_commit,
                   "snapshot_hash": proposal.snapshot_hash, "patch_hash": proposal.patch_hash,
                   "files": proposal.source_files, "patch": proposal.patch,
                   "target_test": proposal.target_test}
    token = os.environ["SANDBOX_SERVICE_TOKEN"]
    try:
        with httpx.Client(timeout=55, trust_env=False) as client:
            response = client.post(os.getenv("SANDBOX_RUNNER_URL", "http://sandbox-runner:8080") + "/run",
                                   headers={"Authorization": f"Bearer {token}"}, json=payload)
            response.raise_for_status()
            result = response.json()
        if result.get("patch_hash") != payload["patch_hash"] or result.get("snapshot_hash") != payload["snapshot_hash"]:
            raise ValueError("Runner returned a mismatched patch or source snapshot")
    except (httpx.HTTPError, ValueError) as exc:
        with SessionLocal.begin() as db:
            proposal = db.get(EngineeringProposal, proposal_id)
            proposal.status = "escalated" if proposal.attempt_number >= 2 else "needs_reinvestigation"
            proposal.error = type(exc).__name__
            audit(db, proposal, "engineering:run", "failed", {"error_type": type(exc).__name__})
        return
    with SessionLocal.begin() as db:
        proposal = db.get(EngineeringProposal, proposal_id)
        proposal.runner_result = result
        proposal.diff = result.get("diff")
        proposal.status = "ready_to_publish" if result.get("status") == "passed" else (
            "escalated" if proposal.attempt_number >= 2 else "needs_reinvestigation")
        audit(db, proposal, "engineering:run", proposal.status,
              {"patch_hash": proposal.patch_hash, "baseline": result.get("baseline", {}).get("cases"),
               "patched": result.get("patched", {}).get("cases")})


def github_call(method: str, repository: str, endpoint: str, body: dict | None = None,
                params: dict | None = None, allow_404: bool = False):
    token = os.environ["GITHUB_TOKEN"]
    with httpx.Client(timeout=15, trust_env=False) as client:
        response = client.request(method, f"https://api.github.com/repos/{repository}{endpoint}",
            headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}",
                     "X-GitHub-Api-Version": "2022-11-28"}, json=body, params=params)
    if allow_404 and response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def publish_exact_patch(proposal: EngineeringProposal) -> tuple[str, str]:
    repository = os.getenv("GITHUB_REPOSITORY", "")
    if repository != proposal.repository or repository == "local_collectops_fixture":
        raise ValueError("Proposal repository is not the configured GitHub repository")
    if not os.getenv("GITHUB_TOKEN"):
        raise ValueError("GITHUB_TOKEN is not configured")
    branch = f"resolveai/{proposal.id[:8]}-{proposal.patch_hash[:8]}"
    owner = repository.split("/", 1)[0]
    prefix = proposal.source_prefix
    if (not re.fullmatch(r"[A-Za-z0-9._/-]{0,200}", prefix)
            or any(part in {"", ".", ".."} for part in prefix.split("/") if prefix)):
        raise ValueError("Repository source prefix is invalid")
    path = f"{prefix}/{proposal.patch['path']}" if prefix else proposal.patch["path"]
    original = proposal.source_files[proposal.patch["path"]]
    updated = original.replace(proposal.patch["old"], proposal.patch["new"], 1)
    existing = github_call("GET", repository, "/pulls", params={"state": "all", "head": f"{owner}:{branch}",
                                                                "base": proposal.base_ref})
    if existing:
        content = github_call("GET", repository, "/contents/" + quote(path, safe="/"),
                              params={"ref": branch})
        if base64.b64decode(content["content"]).decode("utf-8") != updated:
            raise ValueError("Existing pull request branch does not contain the exact approved patch")
        return branch, existing[0]["html_url"]
    base = github_call("GET", repository, "/git/ref/heads/" + quote(proposal.base_ref, safe="/"))
    if base["object"]["sha"] != proposal.base_commit:
        raise ValueError("Base commit changed; new proposal and approvals are required")
    ref_path = "/git/ref/heads/" + quote(branch, safe="/")
    ref = github_call("GET", repository, ref_path, allow_404=True)
    if ref is None:
        try:
            github_call("POST", repository, "/git/refs", {"ref": f"refs/heads/{branch}",
                                                          "sha": proposal.base_commit})
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 422 or github_call("GET", repository, ref_path, allow_404=True) is None:
                raise
    content = github_call("GET", repository, "/contents/" + quote(path, safe="/"),
                          params={"ref": branch})
    current = base64.b64decode(content["content"]).decode("utf-8")
    if current == original:
        try:
            github_call("PUT", repository, "/contents/" + quote(path, safe="/"),
                {"message": f"Fix CollectOps issue {proposal.issue_id}",
                 "content": base64.b64encode(updated.encode()).decode(), "sha": content["sha"], "branch": branch})
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in {409, 422}:
                raise
            latest = github_call("GET", repository, "/contents/" + quote(path, safe="/"),
                                 params={"ref": branch})
            if base64.b64decode(latest["content"]).decode("utf-8") != updated:
                raise
    elif current != updated:
        raise ValueError("Branch contains unexpected changes")
    body = (f"## Summary\n{proposal.summary}\n\n## Evidence\n"
            + "\n".join(f"- {item}" for item in proposal.evidence_ids)
            + f"\n\n## Verification\nTrusted test: {proposal.target_test}\nPatch SHA-256: `{proposal.patch_hash}`")
    try:
        pr = github_call("POST", repository, "/pulls", {"title": proposal.summary[:200],
            "head": branch, "base": proposal.base_ref, "body": body, "draft": True})
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code != 422:
            raise
        existing = github_call("GET", repository, "/pulls", params={"state": "all", "head": f"{owner}:{branch}",
                                                                    "base": proposal.base_ref})
        if not existing:
            raise
        pr = existing[0]
    return branch, pr["html_url"]


@celery_app.task(max_retries=0)
def publish_patch(proposal_id: str):
    with SessionLocal.begin() as db:
        proposal = db.scalar(select(EngineeringProposal).where(
            EngineeringProposal.id == proposal_id).with_for_update())
        if proposal is None:
            raise ValueError("Unknown engineering proposal")
        if proposal.status == "published":
            return proposal.pr_url
        if proposal.status == "publishing":
            return None
        if proposal.status not in {"publish_approved", "publish_failed"} or not approval_is_current(db, proposal, "publish"):
            raise ValueError("Current publication approval is required")
        if not proposal.runner_result or proposal.runner_result.get("status") != "passed":
            raise ValueError("Passing sandbox result is required")
        if digest(proposal.patch) != proposal.patch_hash:
            raise ValueError("Patch changed after approval")
        proposal.status = "publishing"
        db.flush()
        db.expunge(proposal)
    try:
        branch, url = publish_exact_patch(proposal)
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        with SessionLocal.begin() as db:
            proposal = db.get(EngineeringProposal, proposal_id)
            proposal.status = "publish_failed"
            proposal.error = type(exc).__name__
            audit(db, proposal, "engineering:publish", "failed", {"error_type": type(exc).__name__})
        return None
    with SessionLocal.begin() as db:
        proposal = db.get(EngineeringProposal, proposal_id)
        proposal.status = "published"
        proposal.branch = branch
        proposal.pr_url = url
        proposal.pr_number = int(url.rstrip("/").rsplit("/", 1)[-1])
        proposal.pr_state = "open"
        issue = db.get(Issue, proposal.issue_id)
        if issue and issue.status not in {"resolution_verified", "deployed"}:
            issue.status = "pr_open"
        audit(db, proposal, "engineering:publish", "published", {"branch": branch, "pr_url": url})
    return url
