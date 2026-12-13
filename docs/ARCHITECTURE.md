# Architecture and design

ResolveAI is a modular product and engineering platform. Its workflow reads evidence, records decisions, and stops at human gates before changing or publishing code. CollectOps provides a separate, reproducible application to investigate.

## System at a glance

```mermaid
flowchart TB
    User[Browser user] --> Web[ResolveAI · Next.js]
    Web --> API[Platform API · FastAPI]
    Web --> Auth[Better Auth · JWT/JWKS]
    API --> DB[(Platform PostgreSQL + pgvector)]
    API --> Redis[(Redis broker)]
    Redis --> Worker[Celery worker · LangGraph]
    Beat[Celery Beat · follow-ups] --> Redis
    Worker --> Model[OpenAI Responses or AWS Bedrock Converse]
    API --> Model
    Worker --> Tools[Read-only tool gateway]
    Tools --> COAPI[CollectOps API]
    Tools --> CODB[(CollectOps PostgreSQL · read-only role)]
    Tools --> Policy[Business rules and source]
    Worker --> Runner[Restricted sandbox runner]
    Worker --> GitHub[GitHub draft PR API]
    COUI[CollectOps · Next.js] --> COAPI
    COAPI --> CODB
```

| Layer | Responsibility | Main code |
| --- | --- | --- |
| Web and authentication | Sessions, issue workspace, approvals, knowledge and evaluation views | `apps/web` |
| API | Organisation-scoped resources, RBAC, audit, persisted state | `apps/api/app/main.py`, `models.py` |
| Orchestration | Durable classification, investigation, product and engineering tasks | `agent.py`, `workflow_tasks.py`, `investigation.py`, `product.py` |
| Background processes | Work queue, scheduled reminders and PR reconciliation | `worker.py`, `followups.py` |
| Test execution | Compare baseline and patch against trusted regressions | `services/sandbox-runner` |
| Sample system | Seeded customers, agents, payments, calls and logs | `sandbox-app` |

## Agent workflows

```mermaid
flowchart LR
    Intake[Issue and messages] --> Classify[Classify or ask]
    Classify -->|Bug / operational| Investigate[Bounded read-only investigation]
    Classify -->|Feature / enhancement| Product[Requirements and PRD]
    Investigate --> Evidence[Hypotheses and cited evidence]
    Evidence --> Proposal[One-file patch proposal]
    Proposal --> Modify[Human modification approval]
    Modify --> Test[Runner: baseline and patched tests]
    Test -->|Fail| Retry[Reinvestigate · max 2 attempts]
    Test -->|Pass| Publish[Human publication approval]
    Publish --> PR[Draft pull request]
    Product --> Conflict[Clarify / resolve conflicts]
    Conflict --> PRD[Versioned PRD]
    PRD --> Gate[Human PRD approval]
    Gate --> Tickets[Engineering tickets]
```

Celery executes LangGraph threads keyed by issue ID. PostgreSQL checkpoints allow a question to survive process restarts. A unique active-run guard and transaction-scoped lock prevent concurrent work on one issue. Each tool call has validated arguments, a bounded result, an evidence reference and an audit trail. Root-cause recording requires independent evidence source types. New stakeholder statements remain immutable; changing PRD scope invalidates old approval.

## Data model

The platform and CollectOps use separate databases and credentials. Better Auth tables share the platform database but retain separate application responsibility.

| Domain | Important tables | Design purpose |
| --- | --- | --- |
| Identity and work | `organisations`, `memberships`, `issues`, `messages`, `classifications`, `workflow_runs` | Scope users and durable requests. |
| Investigation | `tool_executions`, `evidence`, `hypotheses`, `activity_events`, `audit_events` | Preserve what was observed and why a decision was made. |
| Engineering | `engineering_proposals`, `patch_approvals` | Bind review to an exact source, base commit and patch hash. |
| Product | `stakeholder_requirements`, `requirement_conflicts`, `prd_versions`, `prd_approvals`, `engineering_tickets` | Preserve contradictory statements and versioned decisions. |
| Knowledge and operations | `knowledge_records`, `followups`, `model_calls`, `evaluation_runs`, `evaluation_results` | Verified retrieval, ownership, metrics and measured outcomes. |
| CollectOps | `customers`, `agents`, `payments`, `call_logs`, `application_logs` | Reproducible records for investigation. |

Knowledge versions carry source, authority, verification and validity metadata. PostgreSQL pgvector stores deterministic hashed embeddings; only verified records enter the product graph. This avoids promoting an AI draft into organisational policy.

## Trust and execution boundaries

Better Auth issues signed JWTs; the API verifies JWKS and checks platform membership and role. Investigation tools are read-only and allowlisted. CollectOps database queries use a role denied write access. The runner is non-root, has a read-only trusted-test mount, ephemeral workspace, process limits, no Docker socket and no public network route. It receives source snapshots and a scoped service token rather than application or GitHub secrets.

Modification approval and publication approval are separate. Both bind repository, source prefix, base commit and exact patch hash. A passing targeted regression must not turn an earlier passing test into a failure. The publisher creates a draft PR with deterministic branch and content checks; it never merges or deploys. The issue lifecycle separately records merge, deployment and requester confirmation. See [security](SECURITY.md) for residual risks.

## Runtime and deployment

The local Compose stack runs the API, web, worker, Beat, runner, CollectOps API and web, PostgreSQL and Redis. API `/ready` checks database access; web `/api/health` checks process availability. Both APIs migrate at startup; CollectOps seeds its fixture. The generated local env keeps development independent of optional Neon and Upstash connections. A production release requires a TLS edge, managed secrets, backup strategy and stronger runner isolation; no external release has been verified. See [deployment](DEPLOYMENT.md).

### Demo session path

When `DEMO_MODE=true`, the root route creates a random Better Auth user and a unique `Demo Workspace` organisation, then sets the normal HTTP-only session cookie. The API still verifies a JWT and checks membership for every organisation request. The sidebar role selector updates that visitor's membership through a same-origin server route and writes an audit event. Demo organisations have request and evaluation quotas, and the API rejects GitHub publication even if the user selects the demo administrator role. The fresh-workspace action creates another isolated organisation; it does not erase prior records. See [demo mode](DEMO_MODE.md) and [security](SECURITY.md).
