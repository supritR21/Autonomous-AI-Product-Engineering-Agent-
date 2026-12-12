# Evaluation

The manifest is `apps/api/evaluations/cases.json`; expected answers stay outside runtime agent prompts and knowledge. The evaluation worker records each case as pass, fail or blocked. Blocked means the dependency or real delivery record was absent, and is never counted as a pass.

The recorded local run contained **39 cases: 31 passed, 0 failed, 8 blocked**. Five blocked cases require a live model call that was not available because Bedrock TLS failed. Three require real draft PR, approved PRD and requester-confirmed resolution records. The passing cases cover deterministic routing, permissions, business-rule assertions, approval gates, lifecycle transitions, retrieval and fixture integration. Repeated variants do not prove independent end-to-end journeys.

To rerun after a local stack starts:

```powershell
docker compose -p resolveai_local --env-file .runtime/local.env run --rm --no-deps api python -m app.smoke_evaluations
docker compose -p resolveai_local --env-file .runtime/local.env run --rm --no-deps api pytest -q
```

The evaluation page at `/evaluations` displays stored runs and workflow, tool and model usage. Model cost is shown only if both input and output rates are configured. No claim of five completed live scenarios is made because the original assignment PDF was unavailable and external model and delivery checks remain blocked.
