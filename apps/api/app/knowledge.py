"""Versioned organisation knowledge with verified-only pgvector retrieval."""
import hashlib
import math
import re
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import func, select, text

from .models import AuditEvent, KnowledgeRecord


DIMENSIONS = 256
KINDS = {"business_document", "historical_prd", "bug_resolution", "human_feedback"}


def aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def embedding(content: str) -> list[float]:
    values = [0.0] * DIMENSIONS
    for term in re.findall(r"[\w]+", content.casefold())[:2000]:
        digest = hashlib.sha256(term.encode()).digest()
        slot = int.from_bytes(digest[:2], "big") % DIMENSIONS
        values[slot] += 1.0 if digest[2] & 1 else -1.0
    length = math.sqrt(sum(value * value for value in values)) or 1.0
    return [round(value / length, 6) for value in values]


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(str(value) for value in values) + "]"


def add_knowledge(db, organisation_id: int, actor_id: str, document_key: str, kind: str,
                  title: str, content: str, source_ref: str, verified: bool,
                  valid_from: datetime | None = None, valid_to: datetime | None = None,
                  authority: str = "human") -> KnowledgeRecord:
    if kind not in KINDS or not document_key or not title or not content or not source_ref:
        raise ValueError("Knowledge record is incomplete")
    valid_from, valid_to = aware(valid_from), aware(valid_to)
    if valid_from and valid_to and valid_from >= valid_to:
        raise ValueError("Validity end must follow start")
    if verified and authority not in {"human", "fixture_policy"}:
        raise ValueError("Only human or fixture policy sources may be verified")
    latest = db.scalar(select(func.max(KnowledgeRecord.version_number)).where(
        KnowledgeRecord.organisation_id == organisation_id,
        KnowledgeRecord.document_key == document_key)) or 0
    record = KnowledgeRecord(id=str(uuid4()), organisation_id=organisation_id,
        document_key=document_key, version_number=latest + 1, kind=kind, title=title,
        content=content, source_ref=source_ref, authority=authority,
        verification_status="verified" if verified else "unverified",
        valid_from=valid_from, valid_to=valid_to, created_by=actor_id,
        created_at=datetime.now(timezone.utc))
    db.add(record)
    db.flush()
    if db.bind.dialect.name == "postgresql":
        db.execute(text("UPDATE knowledge_records SET embedding = CAST(:value AS vector) WHERE id = :id"),
                   {"id": record.id, "value": vector_literal(embedding(title + " " + content))})
    db.add(AuditEvent(organisation_id=organisation_id, issue_id=None, actor_id=actor_id,
        action="knowledge:create_version", outcome=record.verification_status,
        details={"record_id": record.id, "document_key": document_key, "version": record.version_number},
        created_at=datetime.now(timezone.utc)))
    return record


def search_knowledge(db, organisation_id: int, query: str, limit: int = 10,
                     include_unverified: bool = False) -> list[dict]:
    if len(query.strip()) < 2 or limit < 1 or limit > 30:
        raise ValueError("Invalid knowledge search")
    if not re.search(r"\w", query):
        raise ValueError("Knowledge search requires words")
    now = datetime.now(timezone.utc)
    if db.bind.dialect.name == "postgresql":
        rows = db.execute(text("""
            SELECT k.id, k.document_key, k.version_number, k.kind, k.title, k.content,
                   k.source_ref, k.authority, k.verification_status, k.valid_from, k.valid_to,
                   1 - (k.embedding <=> CAST(:vector AS vector)) AS score
            FROM knowledge_records k
            WHERE k.organisation_id = :org_id
              AND (:include_unverified OR k.verification_status = 'verified')
              AND k.embedding IS NOT NULL
              AND (k.valid_from IS NULL OR k.valid_from <= :now)
              AND (k.valid_to IS NULL OR k.valid_to > :now)
              AND k.version_number = (SELECT MAX(v.version_number) FROM knowledge_records v
                                      WHERE v.organisation_id = k.organisation_id
                                        AND v.document_key = k.document_key
                                        AND (:include_unverified OR v.verification_status = 'verified'))
            ORDER BY k.embedding <=> CAST(:vector AS vector), k.created_at DESC LIMIT :limit
        """), {"vector": vector_literal(embedding(query)), "org_id": organisation_id,
                 "include_unverified": include_unverified, "now": now, "limit": limit}).mappings().all()
        return [dict(row) for row in rows]
    records = db.scalars(select(KnowledgeRecord).where(KnowledgeRecord.organisation_id == organisation_id)).all()
    newest = {}
    for record in records:
        if not include_unverified and record.verification_status != "verified":
            continue
        if record.document_key not in newest or record.version_number > newest[record.document_key].version_number:
            newest[record.document_key] = record
    terms = set(re.findall(r"[\w]+", query.casefold()))
    results = []
    for record in newest.values():
        if not include_unverified and record.verification_status != "verified":
            continue
        if aware(record.valid_from) and aware(record.valid_from) > now or aware(record.valid_to) and aware(record.valid_to) <= now:
            continue
        words = set(re.findall(r"[\w]+", (record.title + " " + record.content).casefold()))
        score = len(terms & words) / max(len(terms), 1)
        if score:
            results.append({"id": record.id, "document_key": record.document_key,
                "version_number": record.version_number, "kind": record.kind, "title": record.title,
                "content": record.content, "source_ref": record.source_ref, "authority": record.authority,
                "verification_status": record.verification_status,
                "valid_from": record.valid_from, "valid_to": record.valid_to, "score": score})
    return sorted(results, key=lambda item: -item["score"])[:limit]
