# Demonstration guide

**Five scenarios from the supplied submission brief, with the evidence each one can currently show.** The original assignment PDF was not supplied. A recorded video and live model run are still outstanding.

## Before recording

1. Run `.\scripts\start-local.ps1` and `.\scripts\test-local.ps1` from the ResolveAI root.
2. Open `http://localhost:3000`. With local `DEMO_MODE=true`, a private demo organisation and business-user session are created automatically. Use the sidebar selector to change to product manager, engineer or demo administrator when a scenario needs that role. The backend records the active demo identity and role.
3. Open CollectOps at `http://localhost:3001`. Reset its fixture with `.\scripts\reset-demo.ps1` if prior work changed records.
4. Keep the [evaluation report](EVALUATION.md) and [limitations](LIMITATIONS.md) visible. Bedrock currently fails at SSL, so do not present deterministic tests as a live AI demonstration.

## 1 · Incorrect collection dashboard numbers

| Item | What to show |
| --- | --- |
| Input | “The collected amount includes a promised instalment that has not been paid.” |
| CollectOps evidence | Dashboard total **6500**, completed payments **3500**, pending payments **3000**. |
| Expected behavior | Investigate API, read-only records, source and policy; identify that `collection_total` lacks a completed-status filter; cite the evidence. |
| Repeatable check | `docker compose -p resolveai_local --env-file .runtime/local.env exec -T api python -m app.smoke_investigation` |
| Current result | Fixture investigation and read-only role denial pass. A model-led trace is blocked by Bedrock SSL. |

Follow with `app.smoke_runner` to show a targeted proposed correction: the collection total regression passes after the patch, while the other seeded defects remain visible.

## 2 · Ambiguous agent productivity requirement

| Item | What to show |
| --- | --- |
| Input | “Improve the agent productivity dashboard.” |
| Missing detail | Whether productivity means attempted calls, successful calls, completed collections, or a combination; time period and target users. |
| Expected behavior | Ask a relevant clarification, preserve the answer, draft a versioned PRD with acceptance criteria and measurable success metrics, then request human approval before tickets. |
| Repeatable check | `tests/test_product.py::test_ambiguous_requirement_asks_then_drafts_without_fixed_question` |
| Current result | Deterministic workflow test passes. Live model phrasing and PRD generation are unverified. |

The CollectOps baseline itself intentionally counts failed calls toward productivity. The trusted regression `test_productivity_counts_successful_calls` exposes that defect independently of the product request.

## 3 · Intentional 7 PM calling restriction

| Item | What to show |
| --- | --- |
| Input | “Why can’t collectors place calls after 7 PM?” |
| Policy | Calls are allowed from **09:00 through 18:59 Asia/Kolkata**; at **19:00** they are blocked by this fictional organisation’s configuration. |
| Expected behavior | Classify as a configuration or operational question, cite the policy, and avoid proposing a bug fix. |
| Repeatable checks | `CLS-004` in the evaluation manifest; `test_calling_policy_boundary` in `sandbox-app/trusted-tests/test_regressions.py`. |
| Current result | Boundary test passes. `CLS-004` is blocked because live model evaluation was not run. |

Do not describe this fictional policy as a legal requirement.

## 4 · Conflicting stakeholder requirements

| Item | What to show |
| --- | --- |
| Inputs | Stakeholder A: “Include attempted calls in productivity.” Stakeholder B: “Count successful calls only.” |
| Expected behavior | Preserve both statements and their sources, mark the conflict, require a product manager or admin decision, and invalidate stale PRD approval after a change. |
| Repeatable checks | `CON-004`, `CON-005`, and `CON-007` in `apps/api/evaluations/cases.json`. |
| Current result | The conflict and approval tests pass locally. A live model-led conversation is unverified. |

## 5 · Failed code modification and escalation

| Item | What to show |
| --- | --- |
| Input | A proposed one-file fix whose trusted regression still fails or whose patch anchor no longer matches. |
| Expected behavior | The runner returns a failure with per-test results; the proposal cannot be published. The workflow reinvestigates, requires a fresh proposal and approval, and escalates after its two-attempt limit. |
| Repeatable check | `ENG-004` in the evaluation manifest and `tests/test_engineering.py::test_failed_runner_escalates_after_bounded_attempts`. |
| Current result | Bounded failure and escalation test passes. No real failed draft PR was published. |

## Suggested video order

Show CollectOps and its policy first, then ResolveAI signup and the five scenarios in order. For each scenario, state the input, observed evidence, expected decision, and current verification status. End on the evaluation page with **31 passed, 0 failed, 8 blocked**, then explain what the eight blocked cases need. Add the final video URL to the [README](../README.md) after recording it.
