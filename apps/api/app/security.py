import os
from functools import lru_cache

import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import Membership


ROLES = {"business_user", "product_manager", "engineer", "admin"}


@lru_cache(maxsize=4)
def jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_jwk_set=True, lifespan=300)


def current_user(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required")
    token = authorization[7:]
    try:
        jwks = jwks_client(os.environ["JWKS_URL"])
        key = jwks.get_signing_key_from_jwt(token)
        payload = jwt.decode(token, key.key, algorithms=["EdDSA", "ES256", "RS256"],
                             issuer=os.environ["JWT_ISSUER"], audience=os.environ["JWT_AUDIENCE"],
                             options={"require": ["exp", "iss", "aud", "sub"]})
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(401, "Session token expired") from exc
    except jwt.PyJWKClientConnectionError as exc:
        raise HTTPException(503, "Authentication keys unavailable") from exc
    except (KeyError, jwt.PyJWTError, jwt.PyJWKClientError) as exc:
        raise HTTPException(401, "Invalid token") from exc
    return payload["sub"]


def require_membership(org_id: int, allowed_roles: set[str], user_id: str, db: Session) -> Membership:
    membership = db.scalar(select(Membership).where(Membership.organisation_id == org_id,
                                                    Membership.user_id == user_id))
    if membership is None or membership.role not in allowed_roles:
        raise HTTPException(403, "Organisation access denied")
    return membership
