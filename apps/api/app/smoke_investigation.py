"""Check Phase 3 integrations against the running Compose services."""
from uuid import uuid4

import os
from decimal import Decimal

from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import ProgrammingError

from .database import SessionLocal
from .models import Issue, Membership
from .tool_gateway import execute_tool


def main():
    actor, issue_id = "phase3-smoke", str(uuid4())
    with SessionLocal.begin() as db:
        if not db.scalar(select(Membership).where(Membership.organisation_id == 1, Membership.user_id == actor)):
            db.add(Membership(organisation_id=1, user_id=actor, role="engineer"))
        db.add(Issue(id=issue_id, organisation_id=1, title="Collection total mismatch",
                     description="Dashboard includes pending payments", status="open", created_by=actor))
    cases = [
        ("inspect_api", {"endpoint": "/api/dashboard/collections"}),
        ("get_application_logs", {"limit": 5}),
        ("query_collection_data", {"table": "payments", "limit": 10}),
        ("get_database_schema", {"table": "payments"}),
        ("search_knowledge", {"query": "collection completed pending"}),
        ("read_source_file", {"path": "services.py"}),
    ]
    results = {}
    for name, arguments in cases:
        result = execute_tool(issue_id, actor, name, arguments)
        print(name, "success" if result.success else result.error_code, len(result.evidence_ids))
        if not result.success:
            raise RuntimeError(f"{name} failed: {result.error_code}")
        results[name] = result
    dashboard = Decimal(results["inspect_api"].data["collected_amount"])
    rows = results["query_collection_data"].data["rows"]
    completed = sum(Decimal(row["amount"]) for row in rows if row["status"] == "completed")
    pending = sum(Decimal(row["amount"]) for row in rows if row["status"] == "pending")
    policy = results["search_knowledge"].data["documents"][0]["content"]
    source = results["read_source_file"].data["content"]
    assert dashboard == completed + pending and pending > 0
    assert "Only payments with status `completed`" in policy
    assert "def collection_total" in source and "func.sum(Payment.amount)" in source
    print("diagnosis_trace", {"dashboard": str(dashboard), "completed": str(completed),
                              "pending": str(pending), "policy": "completed only",
                              "source": "collection_total has no status filter"})
    reader = create_engine(os.environ["COLLECTOPS_READONLY_DATABASE_URL"])
    try:
        with reader.begin() as connection:
            try:
                connection.execute(text("INSERT INTO application_logs (event, details, created_at) VALUES ('denied', '{}', now())"))
            except ProgrammingError:
                print("readonly_role", "write denied")
            else:
                raise AssertionError("Read-only role unexpectedly allowed writes")
    finally:
        reader.dispose()


if __name__ == "__main__":
    main()
