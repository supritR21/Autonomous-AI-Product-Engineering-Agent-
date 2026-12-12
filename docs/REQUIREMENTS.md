# Requirements and traceability

Source: user supplied ResolveAI blueprint. The original assignment PDF was not provided, so this table covers only requirements in that blueprint. Status is updated as implementation is verified.

| Requirement | Module | Verification | Status |
| --- | --- | --- | --- |
| Functional CollectOps APIs with data | `sandbox-app/backend` | Compose startup; API 200 responses | Verified in Docker |
| Reproducible collection and reporting bugs | `sandbox-app/backend/app/services.py` | Three trusted regression failures | Verified locally |
| Fictional 7 PM calling policy | `sandbox-app/business-rules` | Boundary test | Verified locally |
| Platform authentication and organisation RBAC | `apps/web`, `apps/api` | `scripts/smoke-auth.py` | Verified in Docker |
| Persistent issue triage graph | `apps/api/app/agent.py`, `app/workflow_tasks.py` | Docker tests; `scripts/smoke-issue.py` | Partial: live Bedrock request blocked by TLS failure |
| Read-only investigation and evidence | `apps/api/app/investigation.py`, `app/tool_gateway.py` | 9 Docker tests; live fixture smoke trace | Partial: live model and remote GitHub unverified |
| Code approval and execution | `apps/api/app/engineering.py`, `engineering_tasks.py`, `services/sandbox-runner` | 5 runner tests; live patch smoke | Runner verified, GitHub PR pending |
| PRD, conflicts, tickets and knowledge | `apps/api/app/product.py`, `app/knowledge.py`, `apps/web` | 29 API tests; local migration at head; live model and Neon pending | Phase 5 locally verified, external integration pending |
| Ownership follow-ups | `apps/api` | Phase 6 evaluation | Pending phase 6 |
| Real GitHub PR | `apps/api/app/engineering_tasks.py` | CollectOps baseline verified on remote; application token lacks write access | Publisher implemented; live PR unverified |
| Deployment and evaluation | `docs`, `evaluations` | Smoke and evaluation runs | Pending phase 6–7 |
