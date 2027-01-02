---
type: verdict
title: 'Verdict: alloy-down-alert reviewer round 1'
description: 'reviewer verdict for round 1 of alloy-down-alert: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T08:12:43+00:00'
slug: alloy-down-alert
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The alert, its query and the tests are right. Three sentences of prose claim more than is known or leave out a case. Each has a plain fix that need not come back.

## Checked

- Gates: I ran gate_stamp on the worktree. It is green on fingerprint a6a68782: pre_commit, cli_tests, r1, r2 and r3, none cached. test_openobserve_alerts.py alone: 238 passed.
- r1: the test evaluates the PromQL read from the JSON over all five cases the row names and compares the full instance list. It fails if the query is wrong.
- r2: every clause of fails_when is asserted. The test also pins the MacBook command.
- r3: one sentence must hold both words, and the SQL is compared with a literal. The diff shows both queries unchanged.
- Query inputs, from code: prometheus.yml sets `instance` from the node name on all six nomad targets, so `on(instance)` matches. Both metrics are in the remote-write keep list. All three Nomad templates publish allocation metrics. Both jobs name the task `alloy`.
- Docs facts: 28 + 3 = 31 alerts, both backup jobs are pinned to ubuntu, and traces go through the node's own Alloy.
- No client data in the diff.
- Not checked: the live metrics. Prometheus did not answer from here, so the claim that all six clients export the series rests on the plan.

## Findings

- f1: observability-pipeline.md says the operator "got false alarms". That asserts the backups were good, which was not verified.
- f2: the AlloyDown description gives a cause as fact. The same change's knowledge page says the cause is unknown.
- f3: docs/reference/gcs-backups.md ("`AlloyDown` fires too") and .okf/components/gcs-backups.md:205-207 ("`AlloyDown` fires with them") miss the case where Alloy is already back. The backup alert looks back 26 hours, so it can outlast AlloyDown. A reader who sees no AlloyDown would wrongly rule out missing logs.

## Notes

The plan says NodeDown covers a down client. NomadServerDown is the exact alert, and the docs rightly do not repeat the plan's wording.
