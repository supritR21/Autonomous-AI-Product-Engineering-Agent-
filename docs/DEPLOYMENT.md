# Run locally and deploy

**Choose a path:** [local Windows stack](#local-windows-setup) · [optional live integrations](#optional-live-integrations) · [self deployment plan](#self-deployment-plan) · [troubleshooting](#troubleshooting). The local path is verified; the external path is a handoff plan and has not been executed.

## Local Windows setup

Install Docker Desktop with its Linux engine, Python 3 and PowerShell. From the repository root, use ports 3000, 3001, 8000 and 8001. `start-local.ps1` creates `.runtime/local.env` once with random local passwords and service tokens, builds the images, migrates and seeds databases, and waits for health checks. It does not overwrite an existing local env file.

```powershell
cd E:\NewTopics\aap_ae
.\scripts\start-local.ps1
.\scripts\test-local.ps1
```

Open `http://localhost:3000/signup` for ResolveAI and `http://localhost:3001` for CollectOps. After signing up, grant your account an admin membership:

```powershell
docker compose -p resolveai_local --env-file .runtime/local.env exec api python -m app.grant_membership you@example.com admin
```

Stop without deleting data using `.\scripts\stop-local.ps1`. To inspect a failure, run `docker compose -p resolveai_local --env-file .runtime/local.env ps` and `docker compose -p resolveai_local --env-file .runtime/local.env logs --tail=100 api worker web`. The startup log is `.runtime/local-start.log`. The local environment and logs are ignored by Git.

For a separate disposable install check, use `.\scripts\verify-clean-install.ps1`. It builds an isolated Compose project, checks migrations, signup, organisation isolation, fixture reads, runner behavior and readiness, then removes its containers and volumes. It does not remove the `resolveai_local` data volume.

## Optional live integrations

Edit the ignored `.runtime/local.env`, then restart the stack. The default model path uses OpenAI: set `MODEL_PROVIDER=openai`, `OPENAI_FAST_MODEL=gpt-5.4-mini`, and `OPENAI_API_KEY`. Classification, investigation, product work, ticket drafting and engineering proposals all use this provider. The sample model rates in `.env.example` support estimated cost reporting; review them if you change models or pricing. An exhausted API balance still blocks live calls. Bedrock remains optional via `MODEL_PROVIDER=bedrock`, `AWS_REGION`, `BEDROCK_MODEL_ID` and `AWS_BEARER_TOKEN_BEDROCK`. For draft PR publication, set `GITHUB_REPOSITORY=supritR21/CollectOps`, `GITHUB_SOURCE_PREFIX=backend`, and a fine-grained `GITHUB_TOKEN` with Contents and Pull requests write access for that repository. Do not paste tokens into chat or commit them. A real model request and draft PR have not yet been verified in this environment. The existing `.env` with Neon and Upstash is separate from the generated local environment.

## Self deployment plan

The simplest first deployment is a Linux VM running the Compose services behind a TLS reverse proxy. Install Docker Engine and the Compose plugin; clone both source repositories at reviewed commits. Put production secrets in a host-managed env file outside the repository. Use a managed PostgreSQL server with pgvector and separate application, authentication, CollectOps and read-only credentials. Use a TLS Redis broker. Run migrations before routing traffic and confirm the platform and CollectOps migration heads. Start the API, worker, Beat, web, CollectOps services and runner; verify `/ready` on both APIs and `/api/health` on both web apps. Keep the runner private. Back up PostgreSQL, keep a rollback image and database backup, and watch worker, Beat, API and runner logs during the first live scenario.

The supplied Compose file is configured for localhost ports and includes local PostgreSQL and Redis. Treat it as a development baseline. For a VM, create a deployment override for managed services, host bindings, TLS edge and persistent storage; review all environment variables in `.env.example`. In particular, set `BETTER_AUTH_URL` and `JWT_ISSUER` to the public web origin, `JWKS_URL` to a worker/API reachable JWKS endpoint, `API_INTERNAL_URL` to the private API origin, and `COLLECTOPS_API_URL` to the private sample API origin. Verify JWT issuance and membership after changing origins. Keep database and Redis ports private. Do not expose the runner or internal CollectOps endpoints publicly. Use a separate isolated runner host for production execution of untrusted patches.

`DEMO_MODE` defaults to `false` in the deployment template. For an evaluator-only deployment, read [demo mode](DEMO_MODE.md) before enabling it: use a disposable database, trusted edge rate limiting, no production GitHub write path and a plan to clean up old demo accounts. Set `COLLECTOPS_PUBLIC_URL` to the externally reachable CollectOps address shown on the dashboard.

If deploying the Next.js frontend on Vercel, set its project root to `apps/web`, configure its authentication database and secret, and provide a reachable private or protected API URL for its server-side proxy. This requires adapting the current Compose-only `API_INTERNAL_URL` and validating the Better Auth/JWKS origin settings; the repository has not been exercised on Vercel. The CollectOps frontend can be deployed similarly with its API URL. Consult [Vercel monorepo setup](https://vercel.com/docs/monorepos) and [environment variables](https://vercel.com/docs/environment-variables). Docker Compose override behavior is documented in the [Compose merge reference](https://docs.docker.com/reference/compose-file/merge/).

After deployment, run the local smoke commands against the chosen environment, create a test user, verify organisation denial, issue persistence, fixture investigation and runner behavior. Test Bedrock, Neon, Redis and GitHub separately before claiming an end-to-end scenario. A merge is not a deployment record, and an admin deployment record is not requester confirmation. No external deployment was performed for this project handoff.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Local startup reports a port conflict | Another Compose project may own ports 3000, 3001, 8000 or 8001. Stop that project without `--volumes`, then rerun `start-local.ps1`. |
| API remains unhealthy | Read `docker compose -p resolveai_local --env-file .runtime/local.env logs --tail=100 api postgres` and confirm the database URL and migration state. |
| Web signup fails | Confirm web and API health, `AUTH_DATABASE_URL`, `BETTER_AUTH_URL`, `JWT_ISSUER` and `JWKS_URL` agree on the intended origins. |
| Worker does not process issues | Check worker and Redis logs and the broker URL. The in-app issue state and activity log should show a failure rather than an invented answer. |
| Bedrock request fails | The last local probe returned `SSLError`; verify TLS reachability from the worker before treating the key or model ID as invalid. |
| Neon migration fails | Use the direct Neon host for `MIGRATION_DATABASE_URL`; the last supplied pooled and direct URLs both failed from the API container. Do not replace the working local database until a read-only connection check passes. |
| Draft PR is absent | Confirm a passing runner result, separate publication approval, repository/source prefix and GitHub token permissions. Repository read access alone does not prove write access. |
