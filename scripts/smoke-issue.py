"""Create an issue through the browser proxy and observe its durable workflow run."""
import secrets
import subprocess
import time

import httpx


def main():
    email = f"issue-smoke-{secrets.token_hex(6)}@example.test"
    with httpx.Client(base_url="http://localhost:3000", trust_env=False, timeout=20) as client:
        response = client.post("/api/auth/sign-up/email", json={
            "name": "Issue Smoke", "email": email, "password": secrets.token_urlsafe(24)})
        response.raise_for_status()
        subprocess.run(["docker", "compose", "exec", "-T", "api", "python", "-m",
                        "app.grant_membership", email, "business_user"], check=True)
        created = client.post("/api/platform/v1/organisations/1/issues", json={
            "title": "Collection totals differ", "description": "The dashboard amount differs from the payments."})
        created.raise_for_status()
        issue_id = created.json()["id"]
        for _ in range(20):
            result = client.get(f"/api/platform/v1/organisations/1/issues/{issue_id}")
            result.raise_for_status()
            detail = result.json()
            if detail["runs"][0]["status"] not in {"pending", "running"}:
                assert detail["messages"][0]["role"] == "user"
                kinds = set()
                with client.stream("GET", f"/api/platform/v1/organisations/1/issues/{issue_id}/events") as events:
                    events.raise_for_status()
                    for line in events.iter_lines():
                        if line.startswith("event: "):
                            kinds.add(line[7:])
                        if {"run_started", "run_failed"}.issubset(kinds) or "run_completed" in kinds:
                            break
                assert "run_started" in kinds, kinds
                print(f"Issue {issue_id}: {detail['runs'][0]['status']}")
                return
            time.sleep(1)
        raise AssertionError("Workflow run did not leave pending/running state")


if __name__ == "__main__":
    main()
