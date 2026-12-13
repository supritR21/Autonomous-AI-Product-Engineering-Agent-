# ResolveAI

[Watch the ResolveAI prototype demonstration video](https://drive.google.com/file/d/1OQKdONzoha9_-7EfACnsIOUs5Sq674FJ/view?usp=sharing)

**An evidence grounded product and engineering agent, demonstrated with CollectOps.**

ResolveAI accepts a request, gathers missing context, investigates bugs against real application evidence, drafts product requirements, and prepares code changes for human review. CollectOps is the companion collection application with seeded records, business rules, and three intentional defects.

> **Current status · 13 December 2026:** Local Compose installation and smoke checks pass. The API suite passes **61 tests against PostgreSQL**. The stored deterministic evaluation recorded **31 passed, 0 failed, 8 blocked** out of 39; a separate bounded OpenAI probe passed all five live classification cases once. One live CollectOps investigation completed, while other investigation runs failed on model formatting. A real draft PR, external database and broker connections, and cloud deployment are not verified. See [evaluation](docs/EVALUATION.md) and [limitations](docs/LIMITATIONS.md).

## Explore the project

| If you want to… | Start here |
| --- | --- |
| Run the system | [Quick start](#quick-start), [demo mode](docs/DEMO_MODE.md), and [deployment guide](docs/DEPLOYMENT.md) |
| Understand the design | [Architecture](docs/ARCHITECTURE.md) and [security](docs/SECURITY.md) |
| Explore the interface | [Frontend experience](docs/FRONTEND.md) |
| Reproduce the five assignment scenarios | [Demo guide](docs/DEMO_GUIDE.md) |
| Review evidence and scope | [Evaluation](docs/EVALUATION.md), [requirements](docs/REQUIREMENTS.md), [limitations](docs/LIMITATIONS.md) |
| Understand design tradeoffs | [Decision log](docs/DECISION_LOG.md) |

## What it does

```mermaid
flowchart LR
    A[Request] --> B[Classify and clarify]
    B --> C{Route}
    C -->|Bug or operations| D[Read only investigation]
    C -->|Feature or enhancement| E[Requirements and PRD]
    D --> F[Evidence and proposed patch]
    F --> G[Human approval]
    G --> H[Isolated regression tests]
    H --> I[Human publication approval]
    I --> J[Draft pull request]
    E --> K[Human PRD decision]
    K --> L[Engineering tickets]
```

The product also tracks ownership, blockers, follow-ups, audit events, and evaluation runs. A merge, deployment, and requester confirmation are distinct states. ResolveAI does not automatically merge or deploy a patch.

## Quick start

**Prerequisites:** Windows PowerShell, Python 3, Docker Desktop with its Linux engine, and free localhost ports `3000`, `3001`, `8000`, and `8001`.

From the repository root:

```powershell
.\scripts\start-local.ps1
.\scripts\test-local.ps1
```

Open [ResolveAI](http://localhost:3000) and [CollectOps](http://localhost:3001). The generated local configuration enables demo mode: ResolveAI opens a fresh, isolated workspace without registration. Switch between business user, product manager, engineer and demo administrator in the sidebar. CollectOps exposes its seeded sample records directly.

For ordinary authentication instead, set `DEMO_MODE=false` in `.runtime/local.env`, restart, sign up at `/signup`, and give that account a local admin membership:

```powershell
docker compose -p resolveai_local --env-file .runtime/local.env exec api python -m app.grant_membership you@example.com admin
```

Replace `you@example.com` with the email you used at signup. No demo password is committed. The startup script creates ignored `.runtime/local.env` once, generates local credentials, builds containers, applies migrations, and seeds CollectOps. It does not overwrite your separate `.env` file. Stop without deleting data with `.\scripts\stop-local.ps1`.

## Configuration

| Goal | Variables in `.runtime/local.env` | Notes |
| --- | --- | --- |
| Local database and service authentication | Generated `DATABASE_URL`, `AUTH_DATABASE_URL`, `COLLECTOPS_DATABASE_URL`, read-only URL, passwords, and service tokens | No manual secret is needed for the basic local run. |
| Frictionless local demo | `DEMO_MODE=true`, `COLLECTOPS_PUBLIC_URL` | Generated local env enables demo mode; production template defaults to `false`. |
| Live OpenAI decisions | `MODEL_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_FAST_MODEL` | The local stack uses the configured low-cost model. Five classification probes passed once; investigation formatting remains intermittent. |
| Optional Bedrock decisions | `MODEL_PROVIDER=bedrock`, `AWS_REGION`, `BEDROCK_MODEL_ID`, `AWS_BEARER_TOKEN_BEDROCK` | Minimal Converse calls reached Bedrock but returned `Operation not allowed` for this account. |
| GitHub source and draft PRs | `GITHUB_REPOSITORY`, `GITHUB_SOURCE_PREFIX=backend`, `GITHUB_TOKEN` | Repository read works; draft PR write is unverified. |
| External Neon and Upstash | `DATABASE_URL`, `MIGRATION_DATABASE_URL`, `AUTH_DATABASE_URL`, `REDIS_URL` | Keep local defaults until those external connections pass. |

Use [`.env.example`](.env.example) for the complete variable list. Never commit `.env` or `.runtime/local.env`. After changing local settings, rerun `.\scripts\start-local.ps1` to recreate affected services. The full production configuration is in the [deployment guide](docs/DEPLOYMENT.md).

## Verify and reset

```powershell
# Full API suite
docker compose -p resolveai_local --env-file .runtime/local.env exec -T api pytest -q

# Restricted runner suite
docker compose -p resolveai_local --env-file .runtime/local.env exec -T sandbox-runner python -m pytest -q -p no:cacheprovider tests

# Evaluation manifest and stored results
docker compose -p resolveai_local --env-file .runtime/local.env run --rm --no-deps api python -m app.smoke_evaluations

# Restore CollectOps sample records
.\scripts\reset-demo.ps1
```

The three CollectOps regression failures on its original source are intentional. The runner compares that baseline with a proposed fix; a targeted fix should pass its regression without breaking previously passing checks. For a fresh, disposable installation check, run `.\scripts\verify-clean-install.ps1`.

## Repository map

| Path | Purpose |
| --- | --- |
| `apps/web`, `apps/api` | ResolveAI interface, API, workflows, persistence, and evaluation |
| `sandbox-app/frontend`, `sandbox-app/backend` | CollectOps sample application |
| `sandbox-app/business-rules`, `sandbox-app/trusted-tests` | Policy and independent regression expectations |
| `services/sandbox-runner` | Restricted patch comparison service |
| `infrastructure`, `scripts` | Database bootstrap, Compose overrides, local checks |
| `docs` | Design, decisions, evidence, limitations, and operations |

**Source:** [ResolveAI](https://github.com/supritR21/Autonomous-AI-Product-Engineering-Agent-) · [CollectOps](https://github.com/supritR21/CollectOps)

**Live deployment:** not available · **Demonstration video:** not available. These links should be added after the user deploys and records them.

The original assignment PDF was not provided; the supplied development blueprint and the later deliverables brief are the documented requirement sources.
