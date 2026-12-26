---
type: verdict
title: 'Verdict: cluster-maintainer-deploy plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of cluster-maintainer-deploy: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-26T21:46:52+00:00'
slug: cluster-maintainer-deploy
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The metrics problem is fixed and proven on the live system. The other changes match the code I read in round 1 and bring in no new risk that could break the plan.

## Checked

By reading only. I logged in to no machine and ran no gates.

- Spike 3's script, output and exit code. With no grants, all log, trace and metric reads answer 403. With the two log grants, only those logs open. Adding `metrics:_all_default=AllowGet` opens three PromQL queries, one of them an expression, while traces, `_llm_scores` and `_o2_dbm_server` still answer 403. This answers the risk.
- Rows r1, r3 and r6. r3 now requires metrics and refuses traces and other log streams. r6 requires logs, metrics and Nomad each to answer, so a refused source can no longer hide.
- The Nomad token is now one that Terraform makes and that does not expire, held to `dash-read`.
- The orchestrator starts without the maintainer when there is no GitHub token, and r1 checks it.
- The facts for O1, O2 and O3 against the prose. O3 now lists `deployments/applications/secrets.tf`, and teaching Hermes to use its route is stated as outside the ticket.

## Findings

**p1.** Resolved. The plan gives the login metrics, r3 agrees, and spike 3 names the exact grants.

## Notes

- The spike's write test sent an empty list, so its 200 shows that the call is accepted and not that a row was stored. `scripts/openobserve_mint_service_login.sh` already records that any login may write log rows, so the plan's statement stands.
