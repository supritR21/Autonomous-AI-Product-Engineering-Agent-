# Known limitations and open work

**What is verified:** the local Compose stack, three disposable clean installations, 61 API tests against PostgreSQL, fixture investigation, runner comparison, authentication and organisation isolation. One additional live CollectOps request reached an evidence-backed investigation finding after the reliability changes. The last [evaluation](EVALUATION.md) recorded **31 passed, 0 failed, 8 blocked**. Blocked cases are incomplete evidence, not successes.

## External integrations

| Area | Observed result | Consequence | Next verification |
| --- | --- | --- | --- |
| OpenAI | One live request completed a bug classification and evidence-backed investigation; two other live investigations stopped after two schema-invalid InvestigationStep outputs each. | The low-cost model remains intermittently unable to return valid structured output. The completed classification is now retained on a later failure, but a root cause is not claimed. PRD and patch quality are not established. | Run reviewed end-to-end scenarios and inspect evidence, costs and approvals; consider a stronger model if format failures persist. |
| AWS Bedrock | The current worker reaches Bedrock, but both Claude Haiku 4.5 and Amazon Nova Micro return `ValidationException: Operation not allowed` for a minimal Converse request. | Live classification, questions and PRD quality cannot be assessed. | Check AWS account verification, model availability and the API key's IAM permissions; then rerun the minimal probe before retrying a workflow. |
| Neon PostgreSQL | Supplied pooled and derived direct URLs both fail with `OperationalError` from the API container, though TCP reaches the pooler host. | External database, checkpoint and migration behavior are unverified. | Diagnose SSL or service connection, then migrate and run smoke checks against Neon. |
| Upstash Redis | Last remote worker probe returned `ConnectionError`. | External broker reliability is unverified. | Validate `rediss://` connection and certificate verification from the worker. |
| GitHub publication | Repository read works; no app-created draft PR exists. | Contents and Pull requests write behavior is unverified. | Approve a passing proposal and publish a draft PR with the application token. |
| Cloud deployment | No VM or Vercel release was performed. | DNS, TLS, backups, monitoring and rollback have not been exercised. | Follow [deployment](DEPLOYMENT.md) and record remote smoke evidence. |

The local Compose stack uses its own PostgreSQL and Redis and remains runnable without those external services. No additional secret should be assumed to fix a TLS or database protocol failure without evidence. The Neon password was pasted into chat and should be rotated before deployment.

## Product and evaluation boundaries

- Demo mode skips manual signup by creating isolated Better Auth visitors. Its fresh-workspace action does not delete old demo accounts or organisations; long-running public deployments need retention cleanup. The in-process signup limiter is not a distributed abuse control. The historical Invalid token screenshot was not reproduced with a fresh session; the exact old cause remains unknown.

- Five live classification cases were blocked in the last recorded evaluator run because it did not request model calls. A separate OpenAI probe passed all five once, but does not replace that persisted run or establish repeated answer quality or full scenario completion.
- Three evaluation cases require real draft PR, approved PRD and requester-confirmed resolution records. Those records did not exist in the measured run.
- The supplied deliverables brief identifies five demo scenarios. The original assignment PDF was not supplied, so exact PDF wording and hidden acceptance criteria cannot be verified.
- The CollectOps dashboard total, daily report and productivity calculations are intentionally wrong in the baseline. Independent trusted tests expose them. The 7 PM call restriction is an intentional fictional policy, not a defect or legal claim.
- Sample `gpt-6-luna` pricing is configured for estimated cost tracking. The successful standalone probe was not tied to an organisation or issue and therefore did not produce an application cost record. There is no statistically meaningful live accuracy or latency study yet.

## Security and scale boundaries

The runner is non-root, resource limited, has no public network route or Docker socket, and receives no application or GitHub credentials. It still shares a Docker host and an internal network with platform services. Production execution of arbitrary untrusted code needs a stronger, separately administered boundary. The local Compose ports bind to localhost; there is no production TLS edge, backup schedule, disaster recovery exercise, rate-limit validation or alerting validation. See [security](SECURITY.md).

## Future improvements

1. Restore Bedrock connectivity and run human-scored, repeated live cases for the five demo scenarios.
2. Validate Neon and Upstash end to end, including migrations, checkpoints, task delivery and recovery.
3. Exercise an approved real draft PR, merge status sync, deployment record and requester verification.
4. Deploy behind TLS with managed secrets, backup and rollback tests, stronger runner isolation, and operational alerts.
5. Compare deterministic hashed retrieval with a stronger embedding model using a labelled knowledge set.
