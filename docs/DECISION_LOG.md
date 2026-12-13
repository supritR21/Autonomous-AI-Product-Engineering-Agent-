# Architectural decision log

These are the decisions implemented in the repository, their alternatives, and the tradeoffs still visible in the product. Dates describe the development record; [evaluation](EVALUATION.md) records measured outcomes.

## Decision index

| ID | Decision | Alternatives considered | Why this choice | Consequence |
| --- | --- | --- | --- | --- |
| ADR-01 | Modular FastAPI platform with separate CollectOps sample app | One application; many independently deployed services | Keep platform boundaries clear while making local Compose practical | Two application databases and frontends need coordinated setup. |
| ADR-02 | LangGraph threads with PostgreSQL checkpoints and Celery | CrewAI; custom in-memory orchestration | Persist interrupted questions and route by issue state | PostgreSQL, Redis, worker and Beat are operational dependencies. |
| ADR-03 | AWS Bedrock Converse with schema validation | OpenAI API; unconstrained model text | User selected Bedrock; typed decisions can be validated before actions | Live calls remain blocked by SSL in this environment. |
| ADR-04 | PostgreSQL pgvector and verified knowledge versions | Pinecone; unverified text search | Reuse the application database and keep source, authority and validity beside vectors | Hashed embeddings are deterministic but have limited semantic quality. |
| ADR-05 | Read-only allowlisted investigation tools | Agent access to arbitrary shell, SQL or URLs | Make evidence reviewable and limit impact of model mistakes | Some investigations need human escalation when evidence is unavailable. |
| ADR-06 | Restricted runner and independent trusted tests | Direct shell in worker; tests in writable source tree | Compare a patch without handing it platform secrets or trusted assertions | Shares a Docker host; stronger isolation is needed for arbitrary production code. |
| ADR-07 | Two human approvals bound to exact patch hash | Full autonomy; one broad approval | A reviewed change and published PR must be the same artifact | More review steps; no automatic merge or deploy. |
| ADR-08 | Retrieval of verified knowledge rather than automatic fine-tuning | Continuous fine-tuning; unrestricted AI memory | Easier updates, revocation and provenance | Retrieval quality depends on curation and embedding quality. |
| ADR-09 | Local generated env separate from external `.env` | One shared environment for all runs | Preserve a reproducible local stack when Neon or Upstash fail | Credentials must be copied intentionally for optional live services. |
| ADR-10 | Explicit pass, fail and blocked evaluation results | Treat unavailable integrations as passes or omit them | Keep the submission evidence honest | Current 8 blocked cases prevent full end-to-end acceptance. |
| ADR-11 | Opt-in demo mode with per-visitor Better Auth identity and organisation | Shared administrator account; disabling auth | Remove evaluator friction while preserving JWT, membership and audit checks | Each visitor creates records; public deployment needs durable rate limits and cleanup. |

## Implementation notes and evidence

### 12 December 2026 · Foundation and routing

Compose established a platform API and web app, CollectOps API and web app, PostgreSQL and Redis. Separate database credentials prevent the agent's data reader from writing CollectOps records. Better Auth owns sessions and JWT issuance; the API verifies JWKS and platform membership. Agent workflow runs and questions persist in PostgreSQL. The first fixture smoke identified the seeded collection-total defect from API, database, policy and source evidence.

### 12–13 December 2026 · Reviewable changes

Engineering proposals are limited to one exact replacement in `app/services.py`. Modification and publication approvals bind repository, source prefix, base commit and SHA-256 patch hash. The runner tests the baseline and candidate against read-only trusted tests, then returns a diff and per-test outcomes. A failed attempt requires reinvestigation; two attempts escalate. GitHub publication uses deterministic branches and checks for an existing matching PR to handle retries. The CollectOps baseline is published at `supritR21/CollectOps`; a real app-created draft PR is unverified.

### 13 December 2026 · Product, operations and release

Stakeholder statements and PRD versions are immutable; a human conflict decision cites the original requirements. New scope invalidates previous approval. Verified knowledge is versioned and organisation-scoped. Celery Beat scans blockers and PR status every 15 minutes. Merge, deployment and requester confirmation remain distinct. The final local review passed three isolated clean installs, 38 API tests, and the 39-case evaluation with 31 passes, no failures and 8 blocks. A duplicate queued engineering job now locks the proposal row and returns if work is already active.

## Supplied-source and deployment decisions

### 13 December 2026 · Demo access

The generated local env now enables demo mode, while the deployment template defaults to disabled. Each visitor gets a random Better Auth account and isolated organisation. A sidebar role switch changes server membership and writes an audit event. The API caps demo issues, messages and evaluations and blocks GitHub publication for demo organisations regardless of the mode flag. Two independent sessions passed cross-organisation denial; a business user was denied an admin endpoint; an engineer role switch succeeded. Live AI scenarios remain blocked by Bedrock SSL.

The original assignment PDF was not provided. The user supplied development blueprint and later deliverables brief define the documented scope. The user will perform external deployment; the repository provides a [deployment runbook](DEPLOYMENT.md) and does not claim a live release. The latest local integration probe reached GitHub for reads, but Bedrock failed at SSL. The supplied Neon URL also failed PostgreSQL connection checks despite TCP reachability. These are open limitations, not completed integrations.

### 13 December 2026 · Unassigned demo sessions

An existing Better Auth account without any organisation membership could reach workspace pages but could neither list nor submit requests. Demo entry now creates a new isolated identity and organisation for such a session. The shell and dashboard route an unassigned session to that entry, and request pages resolve membership before using an organisation ID from the URL. This retains server-side organisation denial instead of granting access to a fallback ID. The rebuilt web service passed its build, and a local HTTP probe confirmed recovery from zero organisations, own-organisation requests at 200, and cross-organisation requests at 403.

### 13 December 2026 · Bedrock invocation blocked

The worker has a Bedrock bearer token, targets `ap-southeast-2`, and reaches Converse. A minimal call to both the configured Claude Haiku 4.5 inference profile and Amazon Nova Micro returned `ValidationException: Operation not allowed`. This reproduces the failure independently of the agent prompt and structured-output schema. The workflow now records this exact denial as `blocked` with account-access guidance, and the issue page explains older failed runs the same way. No model answer or successful classification is claimed.

### 13 December 2026 · OpenAI mini model path

The user requested OpenAI with a lower-cost mini model. OpenAI is now the default provider for classification, investigation, product decisions, ticket drafting and engineering proposals; Bedrock remains selectable. Calls share Pydantic structured parsing, capped output tokens, zero SDK retries, no response storage request and token-use recording. The default is `gpt-5.4-mini` with sample input/output rates in the local env. Missing keys and exhausted quota stop runs explicitly. Local tests verify the dispatch and request settings; no live completion is claimed because the key is absent and the user reports expired credit.

### 13 December 2026 · Lower-cost live model

The user added an OpenAI key to `.env`; the active Compose stack reads `.runtime/local.env`, so the key was copied there without displaying it. The selected model is `gpt-6-luna`, with `reasoning.effort=none`, capped output and no SDK retries. OpenAI lists standard token rates of $0.10 input and $0.50 output per million, below the previous mini model's rates. All 41 API tests passed with 3 skipped. A single bounded live classification from the rebuilt worker returned `bug` and one valid evidence ID. Investigation, product decisions, patch quality and full workflow costs remain unverified.

### 13 December 2026 · Readable issue assessment

The issue workspace now presents the latest persisted classification as a structured assessment with its exact justification, model confidence labelled as an estimate, validated source references and a suggested next step. Related request links are resolved from the same organisation's request list. Streamed events are parsed into a deduplicated activity timeline rather than displaying JSON. A potential duplicate explains why it has no separate engineering proposal. The design keeps historical classifications available and leaves approval gates unchanged.

The first headless desktop and mobile review of a fresh demo request exposed an investigation failure: the low-cost model returned one valid JSON object followed by a stray token. The worker now recovers only a single schema-valid leading object with a short non-JSON suffix; multiple objects or invalid fields still fail. A live investigation probe then returned a parsed `inspect_api` step. The API suite passed 42 tests with 3 skipped. Older malformed-output runs display a readable error, while their original stored results remain unchanged. Full issue resolution is still not claimed from this probe.

### 13 December 2026 · Reading-first workspace and CollectOps journeys

The submitted request and actual current outcome now lead the issue workspace. Conversation responses render Markdown without injecting HTML; the composer supports Enter to send, Shift+Enter for a line break and retains a draft on failed submission. Evidence is available through disclosure rather than a permanent narrow column. The sidebar groups existing routes, uses consistent icons and remembers its collapsed state. The evaluation view reads expected inputs and checks from a role-protected manifest endpoint, compares them with persisted results, and polls genuine case progress. CollectOps provides links to three real request journeys and derives the displayed completed-payment comparison from its API. No backend workflow or approval policy was changed.

Both frontend production builds passed and the API test suite passed after the read-only endpoint was added. A desktop and mobile browser check displayed a real invalid-model-output failure, which prevents claiming a successful end-to-end investigation. The sticky composer initially left extra whitespace in the full-page capture and was removed. Complete evaluation browser execution and the five mandatory live AI scenarios remain unverified in this pass.

The product workflow now renders its latest persisted PRD as a document and surfaces its business problem and approval state at the top of the issue. Bug outcomes show only recorded proposal, sandbox and PR states. Failed requirement submissions retain their draft. These display changes passed another frontend production build; a live product-agent PRD was not generated during this review.

### 13 December 2026 · Conversation workspace and partial results

The issue workspace now opens to an independently scrolling conversation feed, with the original request in view and the reply composer anchored at the viewport bottom. Investigation, Engineering, PRD, Activity and Details are compact tabs. The desktop sidebar was reduced and moves role, theme and workspace actions into a profile menu. SSE activity retains run IDs and timestamps; the timeline groups events by run. The evaluation view surfaces the manifest input and observed model response fields.

A fresh browser request demonstrated another two-attempt investigation formatting failure. Although its classification node had completed, the worker previously wrote classification only after the entire graph succeeded, so the UI hid the useful partial decision. The worker now recovers the checkpoint on failure and persists a validated, same-run classification with a deterministic ID. The API's PostgreSQL checkpoint regression verifies this behavior; all 61 API tests passed against the local stack, and the Next.js production build passed TypeScript checking. Schema validation failures are raised without chaining raw model output into worker tracebacks; the visible error names the failed stage. A failed investigation remains failed and does not claim a root cause.

A bounded live OpenAI probe then ran all five manifest classification cases from the local API container. All five returned the expected category with cited input IDs; the calling-restriction case also asked a contextual question. This is a single-shot classification result and does not establish the five complete demonstration journeys or erase the two observed investigation-format failures.

### 13 December 2026 · Phase A reliability investigation

Sanitised model-call records and a reproduced request showed InvestigationStep JSON validation failures on gpt-6-luna; classification had succeeded. The selected model supports Responses structured outputs per the provider documentation. A second bounded schema-compatible generation, explicit refusal and incomplete handling, safe leading-object recovery, and validation-category logging were added. The first new live request still failed on both attempts. Its diagnostic shape showed a valid leading object followed by 98 characters containing structural JSON tokens, so the parser correctly rejected it. A second live request completed classification and an evidence-backed investigation with a recorded root cause. Model usage rows include the actual model, successful token usage, duration and estimated cost; parse failures cannot currently recover usage from the SDK exception.

The graph previously read only the outer state question when interrupted, although nested product interruptions carry their own payload. The worker now validates the typed interrupt payload and persists its question before waiting. Each completed or failed run persists one deterministic assistant update, while generated summaries are excluded from later model context. Follow-up runs reuse a recorded non-duplicate classification; potential duplicates require a cited related request, and candidate retrieval excludes the current issue, prior duplicate assessments and other organisations. Investigation planning retains the original request and prior tool calls, blocks equivalent repeat calls within a run, and escalates after repeated stalls.

A fresh local demo session and role switch could list its organisation and reached an authorised message endpoint, so the historical Invalid token report was not reproduced. The API now distinguishes expired tokens and unavailable signing keys without relaxing verification. The web proxy obtains credentials from the current request, retries read-only requests once with a fresh token, and never replays a write automatically. The reply draft survives a failed submission and page refresh. The local API suite passed 56 tests with 3 PostgreSQL-only tests skipped; the rebuilt PostgreSQL stack passed all 59, including checkpoint and resume tests. One live CollectOps investigation completed; this is evidence for that run, not a guarantee that every model response or mandatory scenario will succeed.
