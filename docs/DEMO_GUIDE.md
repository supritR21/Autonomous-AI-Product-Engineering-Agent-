# Demo guide

Start with `scripts/start-local.ps1`, then run `scripts/test-local.ps1`. Open `http://localhost:3000/signup`; the sample application is at `http://localhost:3001`. Grant your platform user a local admin membership with:

```powershell
docker compose -p resolveai_local --env-file .runtime/local.env exec api python -m app.grant_membership you@example.com admin
```

The five flows below are representative of the supplied blueprint. The original assignment PDF containing its exact required scenarios was not provided.

1. **Collection total investigation.** The CollectOps dashboard includes pending payments. `app.smoke_investigation` confirms the API total of 6500, completed payments of 3500, pending payments of 3000, and the missing status filter in source. The read-only database role denies writes. The live model-led trace remains blocked by Bedrock TLS.
2. **Safe regression patch.** `app.smoke_runner` runs trusted tests on the original source and an exact proposed fix. The collection total regression changes from fail to pass while the other two intentional defects remain visible. The UI supports modification approval, sandbox result review and separate publication approval.
3. **Ambiguous feature request and PRD.** Submit a feature or enhancement issue, record stakeholder statements, resolve a material missing detail, then review the versioned PRD and generated tickets. Deterministic product tests pass; live model drafting remains blocked.
4. **Contradictory stakeholders.** Add two conflicting statements. A product manager or admin must record a decision with references to both; the original statements remain in history. A changed PRD version invalidates its earlier approval and flags tickets for review.
5. **Delivery and requester verification.** The board distinguishes a passing patch, draft PR, merge, deployment record and requester confirmation. A merge alone cannot close an issue as verified. Local lifecycle tests cover these transitions; a live PR and external deployment have not occurred.

For actual model and GitHub demonstrations, add the optional credentials described in `DEPLOYMENT.md`, resolve the external connectivity failures, then run the live smoke checks. Do not present blocked evaluation cases as completed live journeys.
