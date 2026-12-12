"""Exercise the restricted runner with a known CollectOps regression fixture."""
import os
from pathlib import Path

import httpx

from .engineering import FILES, digest


def main():
    root = Path("/approved-source")
    files = {path: (root / path.removeprefix("app/")).read_text(encoding="utf-8") for path in FILES}
    old = "return db.scalar(select(func.coalesce(func.sum(Payment.amount), 0))) or Decimal(\"0\")"
    new = "return db.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.status == \"completed\")) or Decimal(\"0\")"
    if files["app/services.py"].count(old) != 1:
        raise RuntimeError("CollectOps fixture has changed; smoke patch is no longer exact")
    patch = {"path": "app/services.py", "old": old, "new": new}
    payload = {"repository": "local_collectops_fixture", "base_commit": f"local:{digest(files)}",
               "snapshot_hash": digest(files), "patch_hash": digest(patch), "files": files,
               "patch": patch, "target_test": "test_collection_policy"}
    with httpx.Client(timeout=55, trust_env=False) as client:
        response = client.post(os.getenv("SANDBOX_RUNNER_URL", "http://sandbox-runner:8080") + "/run",
                               headers={"Authorization": "Bearer " + os.environ["SANDBOX_SERVICE_TOKEN"]},
                               json=payload)
        response.raise_for_status()
        result = response.json()
    print({"status": result["status"], "baseline": result["baseline"]["cases"],
           "patched": result["patched"]["cases"], "changed_file": result["changed_file"]})
    if result["status"] != "passed":
        raise RuntimeError("Runner did not verify the targeted regression")


if __name__ == "__main__":
    main()
