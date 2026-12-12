"""Bootstrap a demo user's organisation role after Better Auth signup.

Usage: python -m app.grant_membership user@example.com admin
"""
import sys

from sqlalchemy import select, text

from .database import SessionLocal
from .models import Membership
from .security import ROLES


def grant(email: str, role: str):
    if role not in ROLES:
        raise ValueError(f"Unsupported role: {role}")
    with SessionLocal.begin() as db:
        user_id = db.execute(text('SELECT id FROM "user" WHERE email = :email'), {"email": email}).scalar_one_or_none()
        if user_id is None:
            raise ValueError("Sign up before granting membership")
        membership = db.scalar(select(Membership).where(Membership.organisation_id == 1, Membership.user_id == user_id))
        if membership is None:
            db.add(Membership(organisation_id=1, user_id=user_id, role=role))
        else:
            membership.role = role


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python -m app.grant_membership EMAIL ROLE")
    grant(sys.argv[1], sys.argv[2])
