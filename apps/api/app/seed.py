from sqlalchemy import select
from pathlib import Path

from .database import SessionLocal
from .knowledge import add_knowledge
from .models import KnowledgeRecord, Organisation


def seed():
    with SessionLocal.begin() as db:
        if db.scalar(select(Organisation.id).where(Organisation.id == 1)) is None:
            db.add(Organisation(id=1, name="CollectOps Demo"))
        db.flush()
        policy_path = Path("/approved-business-rules/collection-policy.md")
        if policy_path.is_file() and db.scalar(select(KnowledgeRecord.id).where(
                KnowledgeRecord.organisation_id == 1,
                KnowledgeRecord.document_key == "collectops_collection_policy")) is None:
            add_knowledge(db, 1, "fixture_seed", "collectops_collection_policy", "business_document",
                "CollectOps collection and calling policy", policy_path.read_text(encoding="utf-8"),
                "sandbox-app/business-rules/collection-policy.md", verified=True,
                authority="fixture_policy")


if __name__ == "__main__":
    seed()
