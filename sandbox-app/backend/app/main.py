import os
import secrets
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .database import get_db
from .models import Agent, ApplicationLog, CallLog, Customer, Payment
from .services import agent_productivity, calling_allowed, collection_total, daily_report


app = FastAPI(title="CollectOps")


def log_event(db: Session, event: str, details: dict):
    db.add(ApplicationLog(event=event, details=details, created_at=datetime.now(timezone.utc)))
    db.commit()


class PaymentIn(BaseModel):
    customer_id: int
    agent_id: int
    amount: Decimal = Field(gt=0)
    status: Literal["pending", "completed", "failed"]


class CallIn(BaseModel):
    customer_id: int
    agent_id: int


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ready"}


@app.get("/api/customers")
def customers(db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name, "balance": str(c.balance)} for c in db.scalars(select(Customer).order_by(Customer.id))]


@app.get("/api/customers/{customer_id}")
def customer(customer_id: int, db: Session = Depends(get_db)):
    c = db.get(Customer, customer_id)
    if c is None:
        raise HTTPException(404, "Customer not found")
    return {"id": c.id, "name": c.name, "phone": c.phone, "balance": str(c.balance)}


@app.get("/api/payments")
def payments(db: Session = Depends(get_db)):
    return [{"id": p.id, "customer_id": p.customer_id, "agent_id": p.agent_id,
             "amount": str(p.amount), "status": p.status, "created_at": p.created_at.isoformat()}
            for p in db.scalars(select(Payment).order_by(Payment.id))]


@app.post("/api/payments", status_code=201)
def create_payment(body: PaymentIn, db: Session = Depends(get_db)):
    if db.get(Customer, body.customer_id) is None or db.get(Agent, body.agent_id) is None:
        raise HTTPException(422, "Unknown customer or agent")
    payment = Payment(**body.model_dump(), created_at=datetime.now(timezone.utc))
    db.add(payment)
    db.flush()
    db.add(ApplicationLog(event="payment_created", details={"payment_id": payment.id,
        "status": payment.status, "amount": str(payment.amount)}, created_at=datetime.now(timezone.utc)))
    db.commit()
    db.refresh(payment)
    return {"id": payment.id}


@app.get("/api/agents")
def agents(db: Session = Depends(get_db)):
    return [{"id": a.id, "name": a.name} for a in db.scalars(select(Agent).order_by(Agent.id))]


@app.get("/api/agents/productivity")
def productivity(db: Session = Depends(get_db)):
    return [{"agent_id": a.id, "name": a.name, "productive_calls": agent_productivity(db, a.id)}
            for a in db.scalars(select(Agent).order_by(Agent.id))]


@app.get("/api/dashboard/collections")
def dashboard(db: Session = Depends(get_db)):
    amount = str(collection_total(db))
    log_event(db, "dashboard_collections_read", {"collected_amount": amount})
    return {"collected_amount": amount, "currency": "INR"}


@app.get("/api/reports")
def reports(day: date, db: Session = Depends(get_db)):
    amount = str(daily_report(db, day))
    log_event(db, "daily_report_read", {"day": day.isoformat(), "collected_amount": amount})
    return {"day": day.isoformat(), "collected_amount": amount, "currency": "INR"}


@app.get("/api/config/calling-hours")
def calling_hours():
    return {"timezone": "Asia/Kolkata", "start": "09:00", "end_exclusive": "19:00"}


@app.post("/api/dialer/call", status_code=201)
def call(body: CallIn, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    if not calling_allowed(now):
        raise HTTPException(403, "Calls are blocked outside configured calling hours")
    if db.get(Customer, body.customer_id) is None or db.get(Agent, body.agent_id) is None:
        raise HTTPException(422, "Unknown customer or agent")
    log = CallLog(**body.model_dump(), outcome="attempted", created_at=now)
    db.add(log)
    db.flush()
    db.add(ApplicationLog(event="call_attempted", details={"call_id": log.id, "agent_id": log.agent_id}, created_at=now))
    db.commit()
    db.refresh(log)
    return {"id": log.id, "outcome": log.outcome}


@app.get("/internal/logs")
def application_logs(limit: int = 50, authorization: str | None = Header(default=None),
                     db: Session = Depends(get_db)):
    expected = os.getenv("COLLECTOPS_INTERNAL_TOKEN", "")
    if not expected or not authorization or not secrets.compare_digest(authorization, f"Bearer {expected}"):
        raise HTTPException(401, "Internal token required")
    if not 1 <= limit <= 100:
        raise HTTPException(422, "limit must be 1-100")
    rows = db.scalars(select(ApplicationLog).order_by(ApplicationLog.id.desc()).limit(limit)).all()
    return [{"id": row.id, "event": row.event, "details": row.details,
             "created_at": row.created_at.isoformat()} for row in rows]
