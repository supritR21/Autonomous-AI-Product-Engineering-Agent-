"""Read-only investigation tools behind deterministic validation and audit controls."""
import base64
import os
import re
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import ActivityEvent, AuditEvent, Evidence, Issue, Membership, ToolExecution


class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ApiArgs(StrictArgs):
    endpoint: str
    day: date | None = None


class LogsArgs(StrictArgs):
    limit: int = Field(default=30, ge=1, le=100)


class RowsArgs(StrictArgs):
    table: str
    limit: int = Field(default=50, ge=1, le=100)
    status: str | None = None


class SchemaArgs(StrictArgs):
    table: str


class SearchArgs(StrictArgs):
    query: str = Field(min_length=2, max_length=100)


class FileArgs(StrictArgs):
    path: str = Field(min_length=1, max_length=300)


class ListArgs(StrictArgs):
    prefix: str = Field(default="", max_length=200)


class ToolResult(BaseModel):
    execution_id: str
    tool_name: str
    success: bool
    data: dict | list | None
    evidence_ids: list[str]
    error_code: str | None
    error_message: str | None
    duration_ms: int


@dataclass
class SourceResult:
    data: dict | list
    source_type: str
    source_ref: str


class ToolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


API_ENDPOINTS = {
    "/api/dashboard/collections", "/api/payments", "/api/customers", "/api/agents",
    "/api/agents/productivity", "/api/config/calling-hours", "/api/reports",
}
TABLES = {"payments", "customers", "agents", "call_logs", "application_logs"}
REGISTRY = {
    "inspect_api": ApiArgs,
    "get_application_logs": LogsArgs,
    "query_collection_data": RowsArgs,
    "get_database_schema": SchemaArgs,
    "search_knowledge": SearchArgs,
    "find_similar_issues": SearchArgs,
    "list_repository_files": ListArgs,
    "search_source_code": SearchArgs,
    "read_source_file": FileArgs,
}


def redact(value):
    if isinstance(value, str):
        value = re.sub(r"(?i)Bearer\s+[A-Za-z0-9._~+/-]+", "Bearer [REDACTED]", value)
        value = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[EMAIL]", value)
        value = re.sub(r"(?<!\d)\+?\d{10,15}(?!\d)", "[PHONE]", value)
        return value[:16000]
    if isinstance(value, list):
        return [redact(item) for item in value[:100]]
    if isinstance(value, dict):
        return {str(key)[:100]: redact(item) for key, item in list(value.items())[:100]}
    return value


def approved_path(path: str, root: Path) -> Path:
    if not path or path.startswith(("/", "\\")) or "\\" in path or any(part in {".", ".."} for part in Path(path).parts):
        raise ToolError("invalid_path", "Path is not allowed")
    target = (root / path).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ToolError("invalid_path", "Path escapes approved repository")
    return target


def collectops_request(endpoint: str, token: str | None = None, params: dict | None = None):
    base = os.getenv("COLLECTOPS_API_URL", "http://collectops-api:8001").rstrip("/")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with httpx.Client(timeout=5, trust_env=False) as client:
        response = client.get(base + endpoint, headers=headers, params=params)
        response.raise_for_status()
        return response.json()


def github_request(endpoint: str, params: dict | None = None):
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise ToolError("integration_unavailable", "GitHub token is not configured")
    with httpx.Client(timeout=8, trust_env=False) as client:
        response = client.get("https://api.github.com" + endpoint,
                              headers={"Accept": "application/vnd.github+json",
                                       "Authorization": f"Bearer {token}",
                                       "X-GitHub-Api-Version": "2022-11-28"}, params=params)
        response.raise_for_status()
        return response.json()


def source_root() -> Path:
    return Path(os.getenv("APPROVED_SOURCE_ROOT", "/approved-source"))


def repo_config():
    repository = os.getenv("GITHUB_REPOSITORY", "")
    if repository and not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ToolError("invalid_repository", "Configured repository is invalid")
    ref = os.getenv("GITHUB_BASE_REF", "main")
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,100}", ref) or any(
            part in {"", ".", ".."} for part in ref.split("/")):
        raise ToolError("invalid_ref", "Configured repository ref is invalid")
    return repository, ref


def run_source_tool(name: str, args) -> SourceResult:
    repository, ref = repo_config()
    if repository:
        if name == "list_repository_files":
            data = github_request(f"/repos/{repository}/git/trees/{quote(ref, safe='')}", {"recursive": 1})
            if data.get("truncated"):
                raise ToolError("truncated_tree", "Repository tree is too large")
            paths = [item["path"] for item in data["tree"] if item["type"] == "blob" and item["path"].startswith(args.prefix)]
            return SourceResult({"paths": paths[:500], "repository": repository, "ref": ref}, "github_tree", f"github:{repository}:{ref}")
        if name == "search_source_code":
            if ":" in args.query or "\n" in args.query:
                raise ToolError("invalid_query", "Search qualifiers are not allowed")
            data = github_request("/search/code", {"q": f"{args.query} repo:{repository}", "per_page": 30})
            items = [{"path": item["path"], "sha": item["sha"]} for item in data.get("items", [])]
            return SourceResult({"matches": items, "repository": repository}, "github_search", f"github:{repository}:search:{args.query}")
        path = args.path
        approved_path(path, Path("/repository"))
        data = github_request(f"/repos/{repository}/contents/{quote(path, safe='/')}", {"ref": ref})
        if data.get("type") != "file" or data.get("size", 0) > 16000:
            raise ToolError("invalid_file", "Only small source files are readable")
        content = base64.b64decode(data["content"]).decode("utf-8", errors="replace")
        return SourceResult({"path": path, "sha": data["sha"], "content": content}, "github_file", f"github:{repository}:{ref}:{path}")

    root = source_root()
    if not root.is_dir():
        raise ToolError("integration_unavailable", "Approved local source is not mounted")
    if name == "list_repository_files":
        files = [str(file.relative_to(root)).replace("\\", "/") for file in root.rglob("*")
                 if file.is_file() and file.suffix in {".py", ".md"}]
        return SourceResult({"paths": sorted(path for path in files if path.startswith(args.prefix))[:500],
                             "repository": "local_collectops_fixture"}, "local_source_tree", "local_collectops_fixture")
    if name == "search_source_code":
        matches = []
        for file in root.rglob("*"):
            if file.is_file() and file.suffix in {".py", ".md"} and file.stat().st_size <= 16000:
                lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
                for number, line in enumerate(lines, 1):
                    if args.query.casefold() in line.casefold():
                        matches.append({"path": str(file.relative_to(root)).replace("\\", "/"),
                                        "line": number, "text": line[:300]})
                        if len(matches) >= 50:
                            break
            if len(matches) >= 50:
                break
        return SourceResult({"matches": matches, "repository": "local_collectops_fixture"}, "local_source_search", f"local_collectops_fixture:search:{args.query}")
    target = approved_path(args.path, root)
    if not target.is_file() or target.suffix not in {".py", ".md"} or target.stat().st_size > 16000:
        raise ToolError("invalid_file", "Only small approved source files are readable")
    return SourceResult({"path": args.path, "content": target.read_text(encoding="utf-8", errors="replace")},
                        "local_source_file", f"local_collectops_fixture:{args.path}")


def run_tool(name: str, args, org_id: int, issue_id: str, db: Session) -> SourceResult:
    if name == "inspect_api":
        if args.endpoint not in API_ENDPOINTS or (args.endpoint == "/api/reports" and not args.day):
            raise ToolError("endpoint_denied", "Endpoint or arguments are not approved")
        params = {"day": args.day.isoformat()} if args.day else None
        return SourceResult(collectops_request(args.endpoint, params=params), "collectops_api", args.endpoint)
    if name == "get_application_logs":
        token = os.getenv("COLLECTOPS_INTERNAL_TOKEN")
        if not token:
            raise ToolError("integration_unavailable", "CollectOps log token is not configured")
        return SourceResult(collectops_request("/internal/logs", token, {"limit": args.limit}),
                            "collectops_logs", "/internal/logs")
    if name in {"query_collection_data", "get_database_schema"}:
        if args.table not in TABLES:
            raise ToolError("table_denied", "Table is not approved")
        url = os.getenv("COLLECTOPS_READONLY_DATABASE_URL")
        if not url:
            raise ToolError("integration_unavailable", "Read-only database is not configured")
        engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
        try:
            with engine.connect() as connection:
                if name == "get_database_schema":
                    rows = connection.execute(text("SELECT column_name, data_type FROM information_schema.columns WHERE table_schema='public' AND table_name=:table ORDER BY ordinal_position"), {"table": args.table}).mappings().all()
                    return SourceResult({"table": args.table, "columns": [dict(row) for row in rows]}, "collectops_schema", args.table)
                columns = {"payments": "id, customer_id, agent_id, amount, status, created_at",
                           "customers": "id, name, balance", "agents": "id, name",
                           "call_logs": "id, customer_id, agent_id, outcome, created_at",
                           "application_logs": "id, event, details, created_at"}[args.table]
                if args.status and (args.table != "payments" or args.status not in {"pending", "completed", "failed"}):
                    raise ToolError("invalid_filter", "Status filter is not approved")
                where = " WHERE status = :status" if args.status else ""
                rows = connection.execute(text(f"SELECT {columns} FROM {args.table}{where} ORDER BY id LIMIT :limit"),
                                          {"limit": args.limit, "status": args.status}).mappings().all()
                clean = [{key: (value.isoformat() if isinstance(value, datetime) else str(value) if key == "amount" else value)
                          for key, value in row.items()} for row in rows]
                return SourceResult({"table": args.table, "rows": clean}, "collectops_database", args.table)
        finally:
            engine.dispose()
    if name == "search_knowledge":
        root = Path(os.getenv("APPROVED_BUSINESS_RULES_ROOT", "/approved-business-rules"))
        if not root.is_dir():
            raise ToolError("integration_unavailable", "Business rules are not mounted")
        results = []
        terms = [term.casefold() for term in args.query.split() if len(term) > 2]
        variants = {term for token in terms for term in (token, token[:-3] if token.endswith("ing") else token,
                    token[:-3] if token.endswith("ion") else token)}
        for file in root.glob("*.md"):
            content = file.read_text(encoding="utf-8")
            score = sum(content.casefold().count(term) for term in variants)
            if score:
                results.append({"path": file.name, "content": content[:8000], "score": score})
        return SourceResult({"documents": sorted(results, key=lambda item: -item["score"])[:10]},
                            "business_rules", "approved_business_rules")
    if name == "find_similar_issues":
        term = args.query.replace("%", "").replace("_", "")[:100]
        if len(term.strip()) < 2:
            raise ToolError("invalid_query", "Search term is too short")
        rows = db.scalars(select(Issue).where(Issue.organisation_id == org_id, Issue.id != issue_id,
            (Issue.title.ilike(f"%{term}%") | Issue.description.ilike(f"%{term}%"))).limit(20)).all()
        return SourceResult({"issues": [{"id": row.id, "title": row.title,
                             "description": row.description[:500], "status": row.status} for row in rows]},
                            "platform_issues", f"organisation:{org_id}:issues")
    return run_source_tool(name, args)


def execute_tool(issue_id: str, actor_id: str, name: str, arguments: dict,
                 run_id: str | None = None) -> ToolResult:
    started = time.monotonic()
    execution_id = str(uuid4())
    evidence_ids = []
    data = None
    error_code = error_message = None
    source = None
    with SessionLocal.begin() as db:
        issue = db.get(Issue, issue_id)
        if issue is None:
            raise ToolError("issue_not_found", "Issue not found")
        membership = db.scalar(select(Membership).where(Membership.organisation_id == issue.organisation_id,
                                                         Membership.user_id == actor_id))
        allowed = membership is not None and membership.role in {"business_user", "product_manager", "engineer", "admin"}
        if not allowed:
            error_code, error_message = "permission_denied", "Organisation access denied"
        elif name not in REGISTRY:
            error_code, error_message = "tool_denied", "Tool is not registered"
        else:
            try:
                args = REGISTRY[name].model_validate(arguments)
                count = db.scalar(select(func.count(ToolExecution.id)).where(
                    ToolExecution.issue_id == issue_id,
                    ToolExecution.run_id == run_id if run_id else ToolExecution.run_id.is_(None))) or 0
                if count >= int(os.getenv("MAX_TOOL_CALLS", "40")):
                    raise ToolError("tool_limit", "Tool call limit reached")
                source = run_tool(name, args, issue.organisation_id, issue_id, db)
                data = redact(source.data)
                evidence_ids.append(str(uuid4()))
            except ValidationError:
                error_code, error_message = "invalid_arguments", "Tool arguments are invalid"
            except ToolError as exc:
                error_code, error_message = exc.code, str(exc)
            except (httpx.HTTPError, OSError, UnicodeError) as exc:
                error_code, error_message = "integration_error", type(exc).__name__
            except Exception as exc:
                error_code, error_message = "tool_error", type(exc).__name__
        duration_ms = int((time.monotonic() - started) * 1000)
        db.add(ToolExecution(id=execution_id, organisation_id=issue.organisation_id, issue_id=issue_id,
            run_id=run_id, actor_id=actor_id, tool_name=name[:60], arguments=redact(arguments), result=data,
            status="success" if data is not None else "failed", error_code=error_code,
            duration_ms=duration_ms, created_at=datetime.now(timezone.utc)))
        db.flush()
        if source is not None and data is not None:
            db.add(Evidence(id=evidence_ids[0], organisation_id=issue.organisation_id, issue_id=issue_id,
                execution_id=execution_id, source_type=source.source_type, source_ref=redact(source.source_ref),
                content=data, collected_at=datetime.now(timezone.utc)))
        db.add(AuditEvent(organisation_id=issue.organisation_id, issue_id=issue_id, actor_id=actor_id,
            action=f"tool:{name}"[:100], outcome="allowed" if data is not None else "denied",
            details={"execution_id": execution_id, "error_code": error_code},
            created_at=datetime.now(timezone.utc)))
        if run_id:
            db.add(ActivityEvent(issue_id=issue_id, run_id=run_id, kind="tool_execution",
                payload={"tool_name": name, "success": data is not None, "evidence_ids": evidence_ids,
                         "error_code": error_code}, created_at=datetime.now(timezone.utc)))
    return ToolResult(execution_id=execution_id, tool_name=name, success=data is not None, data=data,
                      evidence_ids=evidence_ids, error_code=error_code, error_message=error_message,
                      duration_ms=duration_ms)
