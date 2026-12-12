from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.knowledge import add_knowledge, embedding, search_knowledge
from app.models import Organisation


def test_verified_versions_are_retrieved_without_promoting_ai_drafts():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    with sessions.begin() as db:
        db.add_all([Organisation(id=1, name="One"), Organisation(id=2, name="Two")])
    with sessions.begin() as db:
        approved = add_knowledge(db, 1, "pm", "collection_policy", "business_document",
            "Collection policy", "Only completed payments count", "policy.md", True)
        approved_id = approved.id
        add_knowledge(db, 1, "agent", "collection_policy", "business_document",
            "Collection policy draft", "Pending payments may count", "agent:proposal", False,
            authority="unverified_ai")
        add_knowledge(db, 2, "pm", "other_policy", "business_document",
            "Other organisation", "Completed payments differ", "other.md", True)
        add_knowledge(db, 1, "pm", "expired", "business_document",
            "Old collection policy", "Completed payments counted", "old.md", True,
            valid_to=datetime.now(timezone.utc)-timedelta(days=1))
    with sessions() as db:
        results = search_knowledge(db, 1, "completed payments")
        assert [item["id"] for item in results] == [approved_id]
        assert all(item["verification_status"] == "verified" for item in results)
        drafts = search_knowledge(db, 1, "pending payments", include_unverified=True)
        assert any(item["verification_status"] == "unverified" for item in drafts)
        assert all(item["document_key"] != "other_policy" for item in drafts)


def test_hash_embedding_is_fixed_size_and_repeatable():
    first = embedding("completed payments only")
    assert len(first) == 256
    assert first == embedding("completed payments only")
    assert first != embedding("failed calls only")


def test_unverified_ai_cannot_claim_verified_authority():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    with sessions.begin() as db:
        db.add(Organisation(id=1, name="One"))
    with sessions.begin() as db:
        with pytest.raises(ValueError, match="Only human"):
            add_knowledge(db, 1, "agent", "draft", "human_feedback", "Draft",
                          "AI inferred feedback", "agent:run", True, authority="unverified_ai")
