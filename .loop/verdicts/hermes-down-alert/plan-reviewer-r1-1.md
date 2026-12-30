---
type: verdict
title: 'Verdict: hermes-down-alert plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-down-alert: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T19:57:16+00:00'
slug: hermes-down-alert
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: Nomad's count drops when the Mac goes, and deployments stay under five minutes. One thing must be settled first. Limiting the metric to two jobs conflicts with ADR 0048 and the tests that enforce it, and the plan does not say so.

## Checked

- R1: read the spike's outcome, output and script, and reran its range query over 12 hours. Both groups were 0 at the reboot (17:19 to 17:20) and for 8 minutes when stopped at 17:04. Other gaps are 1 sample long. The evidence answers the risk.
- Metric labels, live: `exported_job`, `task_group`, `job="nomad"`, `node="firebat"`. Only firebat reports it, so losing the Mac does not lose the metric.
- Delivery: `telegram.json` and `docs/reference/monitoring.md` confirm the alert uses OpenObserve's own bot, not Hermes.
- The write rule in `prometheus.yml`, ADR 0048, and `_scoped_keep`, `_le_drop` and `test_scoped_keep_sends_every_other_name_from_any_job` in `cli/tests/test_openobserve_dashboards.py`.
- Series count with the rule's own regexes against live Prometheus: 2,294 kept now. The whole new metric adds 133, so about 2,427 of the 3,000 allowed.
- O2: the runtime Dockerfile installs Playwright in `/opt/browser`, and `browse` only reads.
- Facts against prose: the problems, goals and outcome kinds match. O1's touches do not, see p1.

## Findings

**p1**: "for these two jobs only" needs `exported_job` in the write rule. ADR 0048 allows one keep over `[__name__, job]`, and the tests refuse other source labels or a second drop. Pick one and write it in the plan:

1. Keep the whole name, as `(…);.*`. This is the simplest: no change to the rule's shape, the decision or those tests, and it is within the budget today. The cost is churn: 748 distinct series appeared over 24 hours, against 133 at one moment.
2. Record a small metric of its own in Prometheus for the two jobs, and keep that name. This also fits ADR 0048, and adds a rule file and its wiring to `touches`.
3. Match on `exported_job` in the write rule. This needs a record that supersedes ADR 0048, and changes to `cli/tests/test_openobserve_dashboards.py`. Add both to `touches`.

## Notes

Not findings:

- The spike's "trap" is wrong about `tunnel`. It is a current group in `hermes.hcl`, added with the move, and it runs now. Leaving it out of the query is still sound, because Hermes runs without it, but the query must name the groups: a sum per job would let `tunnel` hide a dead `hermes`.
- The spike did not try the VM stopping while the Mac stays up. The live look could cover that.
- The sentence for `SOUL.md` should carry the launch options `browse` uses (`/usr/bin/chromium`, `--no-sandbox`), since the image has no browser of Playwright's own.
