from datetime import date, datetime, time, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import CallLog, Payment


LOCAL_TZ = ZoneInfo("Asia/Kolkata")


def collection_total(db: Session) -> Decimal:
    return db.scalar(select(func.coalesce(func.sum(Payment.amount), 0))) or Decimal("0")


def daily_report(db: Session, day: date) -> Decimal:
    start = datetime.combine(day, time.min, timezone.utc)
    end = datetime.combine(day, time.max, timezone.utc)
    return db.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.status == "completed", Payment.created_at >= start, Payment.created_at <= end
    )) or Decimal("0")


def agent_productivity(db: Session, agent_id: int) -> int:
    return db.scalar(select(func.count(CallLog.id)).where(CallLog.agent_id == agent_id)) or 0


def calling_allowed(now: datetime) -> bool:
    local = now.astimezone(LOCAL_TZ)
    return time(9, 0) <= local.time().replace(tzinfo=None) < time(19, 0)
