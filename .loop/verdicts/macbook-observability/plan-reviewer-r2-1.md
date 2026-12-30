---
type: verdict
title: 'Verdict: macbook-observability plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of macbook-observability: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T20:09:41+00:00'
slug: macbook-observability
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revised plan settles all three findings from round 1. No open risk could break it.

## Checked

- Read the revised plan in full against the round 1 findings and the code read in that round. The live checks were not run again.
- Prose and facts agree: the 5080 rule, the pf file and the dashboard file are in both. O2 and O3 need O1, which carries the installs, the job's registration and the token.
- R1 still rests on spike:macbook-observability/1, which answers it.

## Findings

- **p1**: resolved. The Firewall bullet admits the Mac to 5080, and O1 lists `deployments/applications/services.tf` and `cli/tests/test_openobserve.py`.
- **p2**: resolved. O1 lists `hermes.pf.j2`, and O2 and O3 now need O1.
- **p3**: resolved. The prose names the one panel that changes, and O1 lists `node-detail.json`.

## Notes

- The recording rules must keep the `job` and `instance` labels, because the alerts and panels filter on `job="node"`.
- ADR 0048 wants a live series count before the apply. Round 1's figure of about 140 more was an estimate.
- Apply the applications root too: until then the job holds a placeholder token and 5080 stays closed to the Mac.
