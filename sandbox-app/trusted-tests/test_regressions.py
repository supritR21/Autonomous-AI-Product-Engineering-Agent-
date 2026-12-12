"""Trusted expectations live outside the application workspace."""
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Agent, CallLog, Customer, Payment
from app.services import agent_productivity, calling_allowed, collection_total, daily_report


def fixture_db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return engine


def populate(db):
        db.add_all([Agent(id=1, name="Asha"), Customer(id=1, name="Meera", phone="1", balance=Decimal("9000"))])
        db.add_all([
            Payment(id=1, customer_id=1, agent_id=1, amount=Decimal("1000"), status="completed", created_at=datetime(2026, 12, 11, 19, 30, tzinfo=timezone.utc)),
            Payment(id=2, customer_id=1, agent_id=1, amount=Decimal("3000"), status="pending", created_at=datetime(2026, 12, 12, 6, tzinfo=timezone.utc)),
        ])
        db.add_all([
            CallLog(id=1, customer_id=1, agent_id=1, outcome="completed", created_at=datetime(2026, 12, 12, 5, tzinfo=timezone.utc)),
            CallLog(id=2, customer_id=1, agent_id=1, outcome="failed", created_at=datetime(2026, 12, 12, 6, tzinfo=timezone.utc)),
        ])
        db.commit()


def test_collection_policy():
    engine = fixture_db()
    with Session(engine) as db:
        populate(db)
        assert collection_total(db) == Decimal("1000")


def test_daily_report_uses_local_day():
    engine = fixture_db()
    with Session(engine) as db:
        populate(db)
        assert daily_report(db, date(2026, 12, 12)) == Decimal("1000")


def test_productivity_counts_successful_calls():
    engine = fixture_db()
    with Session(engine) as db:
        populate(db)
        assert agent_productivity(db, 1) == 1


def test_calling_policy_boundary():
    assert calling_allowed(datetime(2026, 12, 12, 13, 29, tzinfo=timezone.utc))
    assert not calling_allowed(datetime(2026, 12, 12, 13, 30, tzinfo=timezone.utc))
