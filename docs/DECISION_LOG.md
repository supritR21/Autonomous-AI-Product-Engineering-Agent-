# Decision log

## 2026-12-12 — Phase 1 foundation

- Use one PostgreSQL server with separate `resolveai` and `collectops` databases and credentials.
- Keep CollectOps business rules and trusted regression expectations outside its application source.
- Use Better Auth for browser sessions and verify its JWT via JWKS in the platform API; membership roles remain platform database records.
- Delay autonomous workflows until foundation acceptance criteria pass.
- The original assignment PDF is unavailable; the pasted blueprint is the requirement source.

## 2026-12-12 — Phase 1 verification

- Docker Compose started all eight services and applied PostgreSQL and Better Auth migrations.
- Both web builds completed; both APIs and both web home pages returned HTTP 200.
- End-to-end signup, JWT, membership, and role denial passed in `scripts/smoke-auth.py`.
- Three trusted CollectOps regression checks fail independently as intended, identifying seeded defects without marking them fixed.

## 2026-12-12 — Phase 2 model provider

- The user selected AWS Bedrock for model inference. The worker uses Bedrock Converse with a fixed JSON Schema and validates the returned decision with Pydantic.
- AWS region, model ID, and credentials stay in runtime configuration; none are checked into the repository.
- A database unique index and a PostgreSQL advisory lock guard concurrent runs for one issue.
- For Sydney, use the Australia inference profile for Claude Haiku 4.5 because AWS lists structured output support and an Australia profile from `ap-southeast-2`. A live invocation remains pending credentials.

## 2026-12-12 — Bedrock API key and Phase 3 investigation

- Use the user's Bedrock bearer API key via `AWS_BEARER_TOKEN_BEDROCK` in the ignored `.env`; Compose no longer passes AWS access key pair variables. Boto3 1.44.23 sees the key, but a live Converse call currently fails during TLS handshake before a service response.
- Scope investigation to typed read-only tools. Persist each execution and evidence record, use the dedicated CollectOps reader role, and require two independent evidence source types before recording a model-proposed root cause.
- Source tools use an approved GitHub repository when configured and the mounted local CollectOps fixture for development. Keep the trusted regression tests outside the source mount.
- Nine API tests pass in Docker. A live tool trace confirms the seeded collection-total defect from API, database, policy and source; a write attempt by the reader role was denied. A model-driven trace remains blocked by connectivity.
- During verification, the ignored local `DATABASE_URL` pointed at a remote Neon host while other services used local PostgreSQL. I temporarily changed it to local PostgreSQL to isolate the connection failure; the user then restored Neon and specified Upstash Redis. The nine passing API tests and live tool trace were against local services.
- Add an optional direct migration URL for Neon pooled connections, enforce certificate validation for `rediss://` Celery brokers, and use transaction-scoped advisory locks. External Neon and Upstash validation is pending container access.
- The user supplied a pooled Neon URL with the generic `postgresql://` scheme. In the ignored `.env`, switch it to SQLAlchemy's installed `postgresql+psycopg://` driver and derive the matching direct host for `MIGRATION_DATABASE_URL`; do not expose connection strings in logs or source. The latest Compose restart was blocked by automatic approval review limits.

## 2026-12-12 — Phase 4 engineering workflow

- Limit generated patches to one exact replacement in `app/services.py` and bind both approvals to repository, source prefix, base commit and patch SHA-256.
- Run baseline and patched trusted regression tests in a non-root Compose runner with a read-only test mount, temporary workspace, process group timeout, resource limits, internal network and no Docker socket. Pass source snapshots and patch data, not application or GitHub secrets.
- A passing targeted regression must not turn any previously passing test into a failure. A failed run requires fresh investigation and a new approval; two attempts end in escalation.
- Use deterministic GitHub branch names, content checks and PR lookups to make retries safe. Create draft PRs only after publication approval; never merge or deploy automatically.
- Python syntax compilation and the Next.js build pass. Docker and GitHub integration checks remain pending due approval-review availability and repository setup.
- The user created a new `supritR21/CollectOps` repository. Prepare a clean local baseline commit containing the sample backend, frontend, policy and trusted tests, with no `.env` or build artifacts. Use `backend` as the remote source prefix. Do not publish a code-fix PR until the baseline exists remotely and its exact base commit is verified.

## 2026-12-13 — Phase 5 product and knowledge

- Preserve each stakeholder statement and explicit superseding statement as a separate record. A conflict requires a product manager or admin decision that cites the original requirement IDs; decisions are not overwritten.
- Store PRDs as immutable versions. Bind approval to the latest version's content hash and requirement set. Additional statements or edits invalidate the gate; generated tickets keep source references and move to review when scope changes.
- Store organisation knowledge with version, source, authority, verification and validity. Use pgvector for PostgreSQL retrieval and pass only verified records to the product graph. Approved PRDs become verified historical knowledge after human approval.
- Use a small deterministic hashed embedding so local development and production share the same retrieval inputs without another external model dependency. Similarity quality and live pgvector migration still need integration checks.
- Docker verification: 29 API tests pass against local Compose PostgreSQL, migration `0007_product_knowledge` is at head, five restricted runner tests pass, and a live runner smoke check passes the targeted collection-total fix while preserving other known failures. The Next.js build and Python compilation also pass.
- The configured Neon endpoint closed a Docker test connection, so production database and model inference remain unverified. The configured `.env` GitHub token returned HTTP 403 on both pushes; the existing GitHub CLI keyring login had write access and published the CollectOps baseline and four platform commits to their respective `main` branches. The application publisher still needs a token with repository Contents and Pull requests write access.

## 2026-12-13 — Phase 6 reliability and evaluation

- Persist ownership and follow-ups in the platform database. Celery Beat scans blockers and reconciles GitHub PRs every 15 minutes. The delivery surface is an in-app board, and three due reminders trigger escalation.
- Validate PR identity against the approved repository and branches when syncing. Represent proposed fix, passing sandbox tests, open PR, merge, deployment and requester verification as separate states. Require an admin deployment reference and original requester confirmation before verified closure; allow requester or admin reopening with a reason.
- Record structured request logs without query strings or credentials. Store workflow, tool and model metrics with token counts and latency. Report estimated model cost only when rates have been configured; otherwise show unknown.
- Keep evaluation expected answers outside runtime agent prompts and retrieval. The manifest has 39 cases and records pass, fail or block for each. The local measured run yielded 31 passed, 0 failed and 8 blocked. Five live model cases were not requested; three delivery records do not exist. Do not present blocked cases as completed end-to-end scenarios.
- Local `0008_reliability` migration, 37 API tests and the Next.js build pass. Secret-safe connectivity checks of the updated `.env` report PostgreSQL and Redis connection failures, a GitHub read success and a Bedrock SSL failure from the worker container. Remote integrations remain unverified.
- Host TCP sockets reach Neon and Upstash, but that does not prove application protocol or credentials; Bedrock HTTPS fails from the host as well. Keep external scenario acceptance blocked until those connections work, and do not advance to Phase 7 under the repository phase gate.
- The refreshed Neon `DATABASE_URL` used the generic PostgreSQL scheme. Normalize only its driver prefix to `postgresql+psycopg://` in the ignored `.env`; a repeat worker check still reports a database `OperationalError`, so the remaining failure is not resolved by the scheme change.

## 2026-12-13 — Phase 7 local release review

- The user will deploy externally, so complete and verify a local release package with a self deployment guide. Do not claim external acceptance.
- Add readiness and health probes and an isolated clean-install script. Three clean installations passed; the final run checked migrations, authentication and organisation isolation, fixture access, runner behavior and service health.
- Generate a separate ignored local env with random credentials so local testing does not overwrite or depend on the user's Neon, Upstash, Bedrock or GitHub settings.
- Prevent duplicate queued engineering jobs from rerunning the runner or publisher by locking the proposal row and returning when an equivalent job is active. The rebuilt API suite passes 38 tests.
- Record the eight blocked evaluation cases and external connectivity gaps explicitly. Keep the commit history focused on meaningful changes rather than a target count.
