# Current limitations

The original assignment PDF was not supplied. The pasted blueprint is the requirement source, and the five flows in `DEMO_GUIDE.md` are representative rather than a verified match to the PDF's exact mandatory scenarios.

The local release passed three isolated clean Compose installations. The final one checked migrations, Better Auth signup, JWT and membership, admin and cross-organisation denial, CollectOps fixture reads, restricted runner behavior and all four health endpoints. The API suite passes 38 tests. The last stored evaluation contains 39 cases: 31 passed, 0 failed and 8 blocked. Five blocks require live model decisions; three require actual PR, approved PRD and requester-confirmed delivery records. These blocks cannot establish full end-to-end acceptance.

The Bedrock bearer key is supplied through ignored runtime configuration, but a live Converse call failed with TLS `UNEXPECTED_EOF_WHILE_READING`; a host HTTPS probe also failed. Model access and real decision quality remain unverified. The updated Neon and Upstash settings failed application protocol checks from the worker with PostgreSQL `OperationalError` and Redis `ConnectionError`; host TCP reachability alone did not establish authentication or usable service connections. Local PostgreSQL and Redis work for the tests.

The CollectOps source baseline and a health-check commit were pushed to `supritR21/CollectOps`. The application publisher's configured GitHub token has not created a live draft PR. A prior token returned HTTP 403 on push, though the separate GitHub CLI keyring login could push. The publisher requires repository Contents and Pull requests write permission, an approved proposal, a passing runner result and a second publication approval. It does not merge or deploy.

CollectOps intentionally starts with three known defects: its dashboard includes pending payments, its daily report uses a UTC boundary and its productivity count includes failed calls. Trusted regressions are expected to fail on the original source. The fictional 7 PM calling rule is a sample business policy, not a general legal rule.

The Compose runner has no public network or Docker socket, a read-only trusted-test mount and process limits. It shares a Docker host and an internal network with the platform API and worker. Production execution of arbitrary untrusted code needs a separate isolation boundary. The Compose stack binds web and API ports to localhost and has no TLS edge or production backup setup.

The local project has not been deployed to a VM or Vercel. External DNS, TLS, credentials, managed database and Redis connections, backup and rollback, and production alerting remain to be configured and verified by the deployer. See `DEPLOYMENT.md` and `SECURITY.md`.
