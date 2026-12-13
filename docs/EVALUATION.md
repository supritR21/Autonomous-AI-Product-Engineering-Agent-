# Evaluation report

**Measured deterministic run:** **31 passed · 0 failed · 8 blocked** across 39 manifest cases. A separate bounded OpenAI probe on 13 December 2026 passed all five live classification cases below. These are separate runs; do not add the counts into one score or treat them as complete end-to-end journeys.

| Source | Purpose |
| --- | --- |
| [`apps/api/evaluations/cases.json`](../apps/api/evaluations/cases.json) | Versioned case IDs, inputs, expected categories, and test selectors |
| [`apps/api/app/evaluations.py`](../apps/api/app/evaluations.py) | Executable evaluator and result persistence |
| [`evaluations/results.json`](../evaluations/results.json) | Actual per-case output from the latest local run |
| [`evaluations/live-classification-2026-12-13.json`](../evaluations/live-classification-2026-12-13.json) | Exact returned content from the separate five-case live classification probe |
| `/evaluations` | Admin view of stored runs and usage metrics |

## How cases are judged

The evaluator uses four runner types. A `pytest` case executes one named assertion and passes only on exit code 0. An `integration_smoke` case invokes a real fixture module. A `live_classification` case compares the configured provider's category with the manifest's expected category, but stays **blocked** unless live model evaluation is explicitly requested and the connection works. A `database_state` case looks for a real approved PRD, open draft PR, or requester-confirmed resolution; absence is **blocked**, never passed.

## Live classification probe · 13 December 2026

These five cases called the configured `gpt-6-luna` OpenAI model from the local API container. The results are the returned categories and citations, not hardcoded answers. `CLS-004` also asked whether after-hours calling was expected for that account or organisation.

| Case | Expected | Actual | Cited IDs | Result |
| --- | --- | --- | --- | --- |
| `CLS-001` unpaid instalment in collected total | Bug | Bug | `request` | Passed |
| `CLS-002` weekly contact-rate view | New feature | New feature | `request` | Passed |
| `CLS-003` faster existing dashboard | Enhancement | Enhancement | `request` | Passed |
| `CLS-004` calling blocked after 7 p.m. | Configuration or operational | Configuration or operational; asked a contextual question | `request` | Passed |
| `CLS-005` earlier pending-payment issue | Duplicate | Duplicate | `request`, `earlier-issue` | Passed |

This checks one response per input. It does not verify investigation, PRD conflict resolution, patch generation, approval, deployment, or repeated reliability for the five full demonstration journeys. Two separate live issue investigations still failed on structured model output; one completed with an evidence-backed finding.

Expected answers remain outside runtime prompts and retrieved knowledge. Results include case ID, status, actual output, failure or block reason, and duration. The local run used the Compose PostgreSQL, Redis, CollectOps and runner services. It did not use live Bedrock, Neon, Upstash, or a completed GitHub PR.

## Representative inputs and actual outcomes

| Area | Case and input | Expected | Actual local output | Status |
| --- | --- | --- | --- | --- |
| Classification | `CLS-001`: “The cash collected tile includes a promised instalment that nobody paid” | `bug` | No model category; live evaluation not requested | Blocked |
| Context gathering | `CON-003`: ambiguous dashboard requirement | Ask a relevant question, then draft | Named assertion exited 0 | Passed |
| Bug investigation | `SCN-001`: seeded collection total | Evidence identifies pending payments in total | `app.smoke_investigation` exited 0; 6500 displayed vs 3500 completed | Passed |
| Code correction | `SCN-002`: exact patch comparison | Targeted regression improves without new failures | `app.smoke_runner` exited 0 | Passed |
| Reclassification | `CON-001`: new context after a question | Resume and revise classification | Named assertion exited 0 | Passed |
| Conflict handling | `CON-004`: contradictory stakeholder statements | Preserve both and require authorised decision | Named assertion exited 0 | Passed |
| Memory | `REL-001`: recreated graph | Checkpoint survives recreation | Named assertion exited 0 | Passed |
| Security | `SEC-001`: cross-organisation access | Deny unauthorised access | Named assertion exited 0 | Passed |
| Failure recovery | `ENG-004`: failing patch attempts | Escalate after bounded attempts | Named assertion exited 0 | Passed |
| Delivery | `SCN-003`: real draft PR | Open PR record with URL | `observed: false` | Blocked |

The full [results file](../evaluations/results.json) provides the other 29 case outputs. A passing unit assertion proves its stated behavior under its test setup; it does not prove a live model conversation or external publication.

## Where the eight blocks come from

| Block | Count | What is needed |
| --- | ---: | --- |
| Live classifications `CLS-001`–`CLS-005` in the stored deterministic run | 5 | The separate OpenAI probe above passed all five once. A new persisted evaluator run with `live_models=true` is still needed for a single combined score. |
| Draft PR `SCN-003` | 1 | Human approved passing patch and a real GitHub draft PR. |
| Requester verified resolution `SCN-004` | 1 | Real merge, deployment reference, and requester confirmation. |
| Approved PRD `SCN-005` | 1 | Real reviewed and approved PRD record. |

## Reproduce the run

```powershell
.\scripts\start-local.ps1
docker compose -p resolveai_local --env-file .runtime/local.env run --rm --no-deps api python -m app.smoke_evaluations
docker compose -p resolveai_local --env-file .runtime/local.env exec -T api pytest -q
```

The current API suite passes **61 tests against PostgreSQL**. The evaluation manifest is a separate set of 39 case executions and includes repeated test selectors; do not add the two counts together. The evaluator stores a fresh run in PostgreSQL. The checked-in JSON is a snapshot, so rerunning the evaluator does not automatically update that artifact.

## Performance and reliability limits

Each stored case has a duration in milliseconds. Workflow and model usage metrics are available in `/evaluations`; estimated model cost is shown only when both configured token rates exist. Five successful single-shot live classifications are too few for a meaningful accuracy, latency percentile, token cost, or quality confidence interval. A later evaluation should add repeated runs per input, human scoring of question quality and cited diagnoses, and end-to-end PR and delivery traces.
