# Requirements and traceability

Sources: the user supplied development blueprint and later submission brief. The brief identifies five mandatory demonstration scenarios; the original assignment PDF was not supplied. “Verified” means the named local check passed, not that a live model decision or production deployment was completed.

| Requirement | Implementation | Relevant check | Status and limitation |
| --- | --- | --- | --- |
| Working CollectOps application with seeded records | `sandbox-app/backend`, `sandbox-app/frontend` | Clean Compose install; health probes | Verified locally. Its three seeded bugs are intentional. |
| Explicit business rules and independent regression expectations | `sandbox-app/business-rules`, `sandbox-app/trusted-tests` | `app.smoke_runner`; runner tests | Verified. Trusted tests fail on the original buggy source as designed. |
| Authentication and organisation access control | `apps/web`, `apps/api/app/security.py` | `app.smoke_stack`; API tests | Verified with signup, membership, denial and cross-organisation access checks. |
| Durable classification and clarification workflow | `apps/api/app/agent.py`, `workflow_tasks.py` | API tests; workflow smoke; five live OpenAI classifications | Persistence verified locally; all five classification probes passed once. |
| Read-only bounded investigation with cited evidence | `investigation.py`, `tool_gateway.py` | `app.smoke_investigation`; API tests; live issue probe | Verified against local APIs, database, logs, policy and source. One live request reached an evidence-backed finding; two investigation runs failed on model formatting. |
| Separate patch and publication approval | `engineering.py`, `engineering_tasks.py` | `tests/test_engineering.py` | Verified locally; approvals bind the exact repository, base commit and patch hash. |
| Restricted test execution and regression comparison | `services/sandbox-runner`, trusted tests | `app.smoke_runner`; runner tests | Verified locally, including the seeded collection total defect. |
| Draft PR publishing with retry protection | `engineering_tasks.py` | Publisher unit tests and duplicate-job test | Code verified locally. A real draft PR has not been created with the application token. |
| Requirements, conflicts, PRD versions and tickets | `product.py`, product UI | `tests/test_product.py` | Verified with deterministic tests. A live PRD draft and conflict resolution remain unverified. |
| Verified organisation knowledge retrieval | `knowledge.py`, pgvector migration | `tests/test_knowledge.py`; local migration | Verified on local PostgreSQL. External Neon migration remains unverified. |
| Ownership, blockers, reminders, escalation | `lifecycle.py`, `followups.py`, Celery Beat | API tests | Verified locally; reminders appear in the application board. |
| Separate PR, merge, deployment and requester confirmation states | `lifecycle.py`, `followups.py` | Lifecycle tests | Verified locally; real delivery records and external deployment do not exist. |
| Scoped logs, audit and usage metrics | `observability.py`, admin UI | API tests; clean install | Verified locally. Cost stays unknown until rates are configured. |
| Evaluation cases outside runtime prompts | `apps/api/evaluations/cases.json`, `evaluations.py` | Stored 39-case run | 31 passed, 0 failed, 8 blocked; see `EVALUATION.md`. |
| Demo 1: incorrect collection dashboard numbers | CollectOps fixture; `investigation.py` | `SCN-001`, `app.smoke_investigation`; live issue probe | Fixture evidence and one live finding verified; repeated reliability remains unproven. |
| Demo 2: ambiguous productivity requirement | `product.py`, PRD UI | `CON-003`, `test_product.py`; `CLS-002` | Clarification and draft logic verified by test; live feature classification passed once, but a complete PRD conversation remains unverified. |
| Demo 3: intentional 7 PM restriction | CollectOps policy and `calling_allowed` | `CLS-004`, `test_calling_policy_boundary` | Policy boundary passes; live operational classification and contextual question passed once. |
| Demo 4: conflicting stakeholder requirements | `product.py`, requirement and conflict tables | `CON-004`, `CON-005`, `CON-007` | Preservation, decision gate and invalidation verified by tests. |
| Demo 5: failed code change and escalation | `engineering_tasks.py`, runner | `ENG-004` | Bounded retry and escalation verified by test; no live failed publication. |
| Reproducible local install and checks | `docker-compose.yml`, `scripts/*local.ps1`, `verify-clean-install.ps1` | Three isolated clean installs | Verified with migrations, signup, organisation isolation, fixture, runner and readiness. |
| Frictionless restricted demo access | `apps/web/src/app/api/demo`, `apps/web/src/lib/demo.ts`, `apps/api/app/main.py` | Browser entry; two-session isolation and role check; API tests | Demo entry and server role switch verified locally. Public edge rate limiting and retention cleanup remain deployment work. |
| Deployable release guidance | `DEPLOYMENT.md`, `SECURITY.md`, `DEMO_GUIDE.md` | Documentation review | Prepared. External deployment is the user's next step and has not been verified. |
