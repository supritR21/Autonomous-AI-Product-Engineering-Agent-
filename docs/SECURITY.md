# Security review

## Boundaries and access

Better Auth owns browser sessions. The API verifies its signed JWT through JWKS and looks up organisation membership and role in the platform database. Issue and knowledge access is scoped to an organisation. Admin, engineer and product manager actions have separate role checks. A clean install smoke checks signup, an unauthorised admin request and a cross-organisation denial.

The agent can call only typed, read-only investigation tools with allowlisted paths, endpoints and limits. CollectOps database investigation uses a dedicated read-only role; a write attempt was denied in the fixture smoke. Evidence retains source and time. Retrieved documents and tool responses are data, not instructions or policy; only verified knowledge can inform product decisions.

Patch execution needs human modification approval, a passing runner result and separate human publication approval. Both approvals bind the repository, base commit, source path and exact patch hash. The publisher creates a draft PR. Merge and deployment require separate human action. Queued runner and publisher jobs lock the proposal row and return if an equivalent job is already running.

## Runner and secrets

The runner has a read-only trusted-test mount, ephemeral workspace, non-root process, CPU, memory and time limits, no Docker socket and no public network route. It receives a scoped service token, source snapshot and patch payload; application, database, model and GitHub secrets are not passed to it. The API and worker share the internal runner network, so a compromised API or worker is still in the runner's trust boundary. For untrusted production code, move the runner to a separately controlled host or stronger isolation layer before enabling broad patch generation.

Secrets belong in the ignored `.env` or `.runtime/local.env`, never in Git. Local scripts generate persistent random passwords and tokens. Rotate any exposed token. Production must use HTTPS at the web and API edge, restrict network ingress, provide managed secrets, and back up PostgreSQL. The Compose stack binds public ports to `127.0.0.1` and is intended for local development.

## Remaining gaps

Demo mode creates a unique Better Auth identity and organisation for each visitor; it keeps JWT and membership checks, and role switches are audited server-side. Demo organisations cannot publish GitHub PRs and have issue, message and evaluation quotas. Its in-process signup limiter is not sufficient for an internet-facing deployment; use a trusted reverse proxy with durable rate limits and a disposable environment. See `DEMO_MODE.md`.

Live Bedrock, Neon and Upstash connectivity failed during the last external check, so their authentication and transport paths are unverified. The application GitHub token has not produced a real draft PR. The local runner is not a substitute for a dedicated untrusted-code execution service. Rate limiting, alert delivery and disaster recovery have not been validated in production. See `LIMITATIONS.md`.
