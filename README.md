# ResolveAI

ResolveAI is a product and engineering agent platform. CollectOps is the sample collection application with real records, APIs, and deliberately faulty calculations for investigation.

The original assignment PDF was not included with the request. The user supplied blueprint is summarized in `docs/REQUIREMENTS.md`.

## Run locally

On Windows with Docker Desktop's Linux engine and Python 3, run from this repository:

```powershell
.\scripts\start-local.ps1
.\scripts\test-local.ps1
```

Open `http://localhost:3000/signup` for ResolveAI and `http://localhost:3001` for CollectOps. The script creates an ignored `.runtime/local.env` with random persistent local credentials. It does not use or overwrite your existing `.env`. Grant your signed-up user an admin membership with `docker compose -p resolveai_local --env-file .runtime/local.env exec api python -m app.grant_membership you@example.com admin`. Stop with `.\scripts\stop-local.ps1`.

For full instructions and self deployment guidance, see [Deployment](docs/DEPLOYMENT.md). The local API suite has 38 passing tests; the last recorded evaluation has 31 passes, 0 failures and 8 blocked cases. Live Bedrock and remote infrastructure remain unverified. See [Limitations](docs/LIMITATIONS.md).

## Project documents

- [Architecture](docs/ARCHITECTURE.md)
- [Requirements and traceability](docs/REQUIREMENTS.md)
- [Security review](docs/SECURITY.md)
- [Evaluation](docs/EVALUATION.md)
- [Demo guide](docs/DEMO_GUIDE.md)
- [Decision log](docs/DECISION_LOG.md)
- [Limitations](docs/LIMITATIONS.md)

## Manual Compose setup

Copy `.env.example` to `.env` and replace the example passwords and secrets. Start Docker Desktop, then run `docker compose up --build`. The platform UI is on port 3000, its API on 8000, CollectOps UI on 3001, and its API on 8001. PostgreSQL and Redis are available only on the Compose network.

The APIs migrate and seed their databases on startup. Better Auth migrates its own authentication tables. Create an account at `/signup`, then grant access with `docker compose exec api python -m app.grant_membership you@example.com admin`. This bootstrap command is for local administration. Run `scripts/reset-demo.ps1` to restore CollectOps records. Run `python scripts/smoke-auth.py` to check signup, token validation, membership, and admin denial.

The CollectOps dashboard intentionally includes pending payments. Its daily report uses a UTC boundary and its productivity count includes failed calls. The expected rules are in `sandbox-app/business-rules/collection-policy.md`, and `sandbox-app/trusted-tests` should fail until those defects are fixed. The 7 PM call restriction is an intentional fictional organisation policy.

## Phase 2 model configuration

Set `MODEL_PROVIDER=bedrock`, `AWS_REGION=ap-southeast-2`, `BEDROCK_MODEL_ID`, and `AWS_BEARER_TOKEN_BEDROCK` in the ignored `.env` file. The Compose worker passes the Bedrock API key directly to Boto3; no AWS access key pair is needed. Choose a model or inference profile that supports Converse structured outputs. Run `docker compose exec -T worker python -m app.smoke_bedrock` for one live request. `python scripts/smoke-issue.py` verifies issue submission and a durable workflow run through the web proxy.

For Neon, set `DATABASE_URL` to the platform database connection string. If it uses a pooled `-pooler` host, set `MIGRATION_DATABASE_URL` to the direct Neon connection string for Alembic. For Upstash TCP Redis, set `REDIS_URL` to its `rediss://` URL; the worker enforces `ssl_cert_reqs=required`. The local CollectOps and Better Auth databases can continue using their separate Compose PostgreSQL URLs.

## Phase 3 investigation

With `ENABLE_INVESTIGATION=true`, bug and operational classifications enter a bounded investigation graph. The tool gateway reads approved CollectOps API endpoints, application logs, read-only database records and schema, business rules, similar issues, and source files. Set `GITHUB_REPOSITORY` and `GITHUB_TOKEN` to use an approved remote repository; otherwise source tools read the mounted local CollectOps fixture. Tool calls and evidence are persisted with source references, timestamps, and audit events. `docker compose exec -T api python -m app.smoke_investigation` verifies the live fixture integrations and the database reader role.

## Phase 4 engineering review

For investigated bugs, an engineer or admin can generate a proposed one-file CollectOps service fix in the issue workspace. The proposal displays its evidence, exact replacement, repository, source path, base commit and SHA-256 hash. A human approves the modification before the runner copies the source into an ephemeral workspace and runs the trusted regression suite before and after the change. The result includes the diff and per-test outcomes. Failed tests require reinvestigation and a fresh proposal, with a two-attempt limit. A second approval binds publication to the same source path, repository, base commit and patch hash.

To publish a draft pull request, set `GITHUB_REPOSITORY=owner/repo`, `GITHUB_TOKEN`, and `GITHUB_SOURCE_PREFIX` in the ignored `.env`. The prefix is the directory containing `app/services.py`; use `.` if it is at repository root. The repository must contain the approved CollectOps backend files. The publisher checks the base commit, creates a deterministic branch, writes the exact approved file and creates a draft PR. It never merges or deploys. The runner has a read-only trusted-test mount, temporary workspace, resource and time limits, and no public network or Docker socket.

Check the runner with `docker compose exec -T sandbox-runner python -m pytest -q -p no:cacheprovider tests`, then exercise its real baseline and patch comparison with `docker compose exec -T api python -m app.smoke_runner`. Run platform tests with `docker compose exec -T api pytest -q`. The first baseline of a newly created GitHub repository must contain the CollectOps files before a proposal can bind to a real commit.

## Phase 5 product and knowledge

With `ENABLE_PRODUCT=true`, new features and enhancements enter the product graph. It records each stakeholder statement as an immutable requirement, asks a contextual question when a material detail is missing, and drafts a PRD with objectives, affected users, requirements, alternatives, acceptance criteria, measurable metrics, risks, edge cases, dependencies and open questions. Contradictory statements remain visible until a product manager or admin records a decision. The issue workspace supports PRD edits as new versions, version history, hash-bound approval and approval-gated engineering tickets. New statements or PRD versions invalidate affected approval and mark existing tickets for review.

The knowledge page stores organisation-scoped versions of business documents, approved PRDs, bug resolutions and human feedback with source, authority, verification and validity dates. PostgreSQL uses pgvector for retrieval. The product graph retrieves verified knowledge only; unverified AI material cannot become policy automatically. The ticket board shows generated work and its source requirement references. Run `docker compose exec -T api pytest -q tests/test_product.py tests/test_knowledge.py` to check the product and knowledge rules.

## Phase 6 follow-ups and evaluation

The worker and Celery Beat scan every 15 minutes for unanswered questions, pending PRD or patch approvals, blocked tickets, and open pull requests. Due items appear in the follow-up board; three reminders escalate them. GitHub PR status is read back from GitHub and kept separate from deployment and requester confirmation. An admin records a deployment reference after a verified merge, and only the original requester can confirm a delivered resolution. Requesters and admins can reopen unresolved issues.

Admins can run the evaluation manifest from `/evaluations`. Its 39 cases include deterministic assertions, live classification cases, and real integration and delivery checks. Results are stored with pass, fail and blocked counts; a blocked case is never treated as a pass. The same page shows workflow, tool and model usage metrics. Model cost remains unknown until both per-million-token rates are configured. The test cases and expected answers live in `apps/api/evaluations/cases.json`, outside runtime agent prompts and knowledge. Use `docker compose run --rm --no-deps api python -m app.smoke_evaluations` to run the deterministic suite against a configured platform database and running fixture services.
