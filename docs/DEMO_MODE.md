# Frictionless demo mode

Demo mode is for the local or separately isolated evaluation stack. It removes registration from the **default visit**, while retaining Better Auth sessions, JWT validation, organisation membership checks and audit history.

## Enable or disable

The generated `.runtime/local.env` uses `DEMO_MODE=true`. The checked-in `.env.example` defaults to `false`. Change the value in the ignored env file and restart the web service; the API's demo resource restrictions apply to demo organisations even when mode is later disabled.

```powershell
docker compose -p resolveai_local --env-file .runtime/local.env up -d --force-recreate web api
```

With demo mode on, visit `http://localhost:3000`. The app creates a random demo identity and organisation, then redirects to its dashboard. No password is shown or committed. The normal `/login` and `/signup` routes remain available for non-demo use. With demo mode off, `/` shows the ordinary landing page and `/dashboard` redirects unauthenticated visitors to `/login`.

## What each visitor gets

1. The server creates a unique Better Auth user and its HTTP-only session cookie.
2. The server creates a unique `Demo Workspace` organisation with a `business_user` membership.
3. The sidebar role selector updates that membership on the server to business user, product manager, engineer or demo administrator. Each switch writes an audit event. The frontend does not grant roles by changing a local variable.
4. The existing platform API still validates JWTs and membership. Other visitors' organisation IDs return 403.
5. “Start a fresh workspace” gives the visitor a new identity and organisation. Prior demo records remain stored but are no longer available from that new session.

The CollectOps sample app is directly accessible at `COLLECTOPS_PUBLIC_URL` (localhost port 3001 by default). It contains only seeded sample records. Its known reporting defects and trusted regression tests are unchanged.

## Safeguards

| Control | Current behavior |
| --- | --- |
| Organisation isolation | One organisation per visitor; backend membership checks reject cross-visitor reads and writes. |
| Role checks | Existing server RBAC remains active; business users cannot call admin endpoints. |
| External writes | Demo organisations cannot publish a GitHub PR through the API. |
| Resource budgets | At most 8 issues per demo organisation, 20 messages per issue, and one deterministic evaluation run. Live model evaluation is disabled. |
| Session creation | In-process limit of 10 demo starts per reported IP per hour. This is a convenience limit, not a distributed public rate limiter. |
| Reset | Fresh workspace without deleting other visitors' data. |

**Before a public deployment:** put the app behind a trusted TLS reverse proxy with a durable edge rate limit; restrict or disable model calls and external writes; use a disposable database and bounded account retention; isolate the runner on separate infrastructure; and confirm the `BETTER_AUTH_URL` origin and proxy headers. The current Compose stack binds web ports to localhost. Do not use a demo administrator as a production administrator.

## Verification

Local execution verified direct entry to the dashboard, no signup prompt, a server-side switch to engineer, two independent visitor organisations, own-organisation 200 responses, cross-organisation 403 responses, and a business-user denial on the admin endpoint. The API suite passes 39 tests and both frontend builds pass. Live Bedrock calls remain blocked by SSL, so the five scenario shortcuts are real request starters but do not prove live AI completion. See [evaluation](EVALUATION.md) and [limitations](LIMITATIONS.md).

The new-request form resolves the organisation from the authenticated session. A stale URL using `org=1` is corrected to the visitor's actual organisation before submission; a direct API request to `org=1` still returns 403. The local integration check confirmed the same sample request succeeds with the correct organisation and returns 201.

If an older login has no organisation membership, opening `/` or any workspace page now starts a new private demo workspace. The Requests and New request pages resolve the active organisation before loading or submitting data, and repair a stale `org` URL. The backend still denies requests for other organisations. If you see an old “No workspace is assigned” or “Organisation access denied” screen after updating the stack, refresh `http://localhost:3000/` so the browser loads the new web bundle. A local probe verified an unassigned account gained one demo workspace, its own requests returned 200, and a cross-organisation request returned 403.
