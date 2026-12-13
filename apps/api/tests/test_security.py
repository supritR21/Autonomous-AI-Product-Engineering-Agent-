from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Membership, Organisation
from app.security import require_membership
from app.main import evaluation_cases, is_demo_org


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


def test_demo_organisation_boundary_persists_when_mode_is_off():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([Organisation(id=1, name="CollectOps Demo"),
                    Organisation(id=2, name="Demo Workspace visitor-2")])
        db.commit()
        assert not is_demo_org(db, 1)
        assert is_demo_org(db, 2)


def test_evaluation_case_definitions_require_membership_and_reader_role():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([Organisation(id=1, name="One"), Organisation(id=2, name="Two")])
        db.add_all([Membership(organisation_id=1, user_id="manager", role="product_manager"),
                    Membership(organisation_id=1, user_id="reader", role="business_user")])
        db.commit()
        manifest = evaluation_cases(1, "manager", db)
        assert next(item for item in manifest if item["id"] == "CLS-001")["request"]
        assert next(item for item in manifest if item["id"] == "CLS-001")["expected_category"] == "bug"
        for org_id, user_id in [(2, "manager"), (1, "reader")]:
            try:
                evaluation_cases(org_id, user_id, db)
                assert False, "evaluation definition should be denied"
            except HTTPException as exc:
                assert exc.status_code == 403
