from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Membership, Organisation
from app.security import require_membership


def test_organisation_isolation_and_roles():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([Organisation(id=1, name="One"), Organisation(id=2, name="Two")])
        db.add(Membership(organisation_id=1, user_id="user-1", role="business_user"))
        db.commit()
        assert require_membership(1, {"business_user"}, "user-1", db).role == "business_user"
        for org_id, roles in [(2, {"business_user"}), (1, {"admin"})]:
            try:
                require_membership(org_id, roles, "user-1", db)
                assert False, "access should be denied"
            except HTTPException as exc:
                assert exc.status_code == 403
