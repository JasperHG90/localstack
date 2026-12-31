---
type: verdict
title: 'Verdict: remember-refusals plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of remember-refusals: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T11:22:46+00:00'
slug: remember-refusals
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works against the code and config in the repository, and I found no unlisted technical risk that would break it. One fact is wrong: O2 is a behaviour, not support. Correct it so that plan.split decides on the real shape, then review again.

## Checked

By reading only. I ran no tests and queried no live service, and I took the refusal counts from the plan as given.

- `Known` in `tools.go` looks only for log lines under the exact name over three days, through `searchLogs`, which adds the line to `seen`. The plan describes this correctly.
- `nomadStatus` already reads `/v1/jobs` with the optional Nomad client, and the diagnostician's token carries the `dash_read` policy, which `dash.hcl` describes as including list-jobs. Compose for the board sets `NOMAD_URL`, and its proxy allows that host.
- `prometheus.yml` sends `up` from every job to OpenObserve. Job `node` relabels `instance` to the host name and includes `orange-pi-rv2`. Job `cluster_maintainer` exists.
- `remember` stops at the first failed check, and the limits, the three facts per task and the copied-words rule are missing from the tool and field descriptions.
- Problems, goals, needs and touches against the prose.

## Findings

- p1: O2 is `kind: support` with `needs: none`, and O1 does not need it. It fixes P2 by itself, and better descriptions with one combined refusal help even if O1 never lands. The planner's rule keeps `support` for an outcome that only serves another. Set it to `behaviour` and let plan.split judge. If the two should stay in one ticket because both edit `memory.go`, that is a case to make at the split step.

## Notes

For the builder, not findings:

- When no place answers, the error text does reach the model, so it must still go through `failed` into `seen`. Only what a lookup finds and does not show should stay out.
- The limits use `len`, which counts bytes, while the text says characters.
- `openobserve_test.go` also calls `Known`, and already ingests an `up` series that a node lookup by metric can use.
