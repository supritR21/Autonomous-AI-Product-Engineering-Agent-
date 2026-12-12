from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import delete, text

from .database import SessionLocal
from .models import Agent, ApplicationLog, CallLog, Customer, Payment


def seed():
    with SessionLocal.begin() as db:
        for table in (ApplicationLog, CallLog, Payment, Customer, Agent):
            db.execute(delete(table))
        db.add_all([Agent(id=1, name="Asha"), Agent(id=2, name="Ravi")])
        db.add_all([
            Customer(id=1, name="Meera Shah", phone="+910000000001", balance=Decimal("9000")),
            Customer(id=2, name="Farhan Ali", phone="+910000000002", balance=Decimal("5000")),
        ])
        db.flush()
        db.add_all([
            Payment(id=1, customer_id=1, agent_id=1, amount=Decimal("1000"), status="completed", created_at=datetime(2026, 12, 11, 19, 30, tzinfo=timezone.utc)),
            Payment(id=2, customer_id=2, agent_id=2, amount=Decimal("2000"), status="completed", created_at=datetime(2026, 12, 12, 5, 0, tzinfo=timezone.utc)),
            Payment(id=3, customer_id=1, agent_id=1, amount=Decimal("3000"), status="pending", created_at=datetime(2026, 12, 12, 6, 0, tzinfo=timezone.utc)),
            Payment(id=4, customer_id=2, agent_id=2, amount=Decimal("500"), status="completed", created_at=datetime(2026, 12, 12, 18, 30, tzinfo=timezone.utc)),
        ])
        db.add_all([
            CallLog(id=1, customer_id=1, agent_id=1, outcome="completed", created_at=datetime(2026, 12, 12, 5, tzinfo=timezone.utc)),
            CallLog(id=2, customer_id=1, agent_id=1, outcome="failed", created_at=datetime(2026, 12, 12, 6, tzinfo=timezone.utc)),
        ])
        db.flush()
        if db.bind.dialect.name == "postgresql":
            for table in ("agents", "customers", "payments", "call_logs"):
                db.execute(text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), (SELECT MAX(id) FROM {table}))"))


if __name__ == "__main__":
    seed()
