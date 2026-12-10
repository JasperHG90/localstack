---
type: verdict
title: 'Verdict: openobserve-log-dashboards plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of openobserve-log-dashboards: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-10T07:42:29+00:00'
slug: openobserve-log-dashboards
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round 1 findings are fixed. Spikes 3 to 5 measured real volume, the plan now defaults every log dashboard to 1 h and pins it in a test, and the quoted-title escape is limited to "Live tail" and "Error tail", with the old sentences checked as gone. One risk is still open. At 1 h, memory grows with every open and no run showed it stop, so ordinary use of the new dashboards could still OOM-kill OpenObserve. The plan calls R3 settled anyway.

## Checked

- Prior verdict `plan-reviewer-r1-1.md`, findings p1 and p2.
- Spike 3: exit 1, unflushed WAL baseline. The plan rightly leans on 4 and 5 instead.
- Spike 4: steady state at 24 h gives 814 then 983 MiB, anon does not come back down between rounds, two tabs OOM with the memory cache off. This matches the plan's figures.
- Spike 5: summary table: P-1h [468, 528, 583] and 678 with two tabs. 6 h and both 24 h ZO_* variants go past 900. That matches R3 as written, including "about 55 MiB per open, no plateau".
- `deployments/applications/services/openobserve.hcl`: memory = 1024. All 12 dashboard files exist and hold `defaultDatetimeDuration`. The 11 existing files carry the "openobserve-log-dashboards" / "logs are not in OpenObserve" sentences that O1's check now forbids, so p2's fix bites.
- 2.0 facts: O1 and O2 still match the prose. The 1 h default and the description sentence check are inside O1's touches (the dashboards folder and the test).

## Findings

- p1 (resolved): spikes 4 and 5 measured a day of volume under 1024 MiB, and the plan sets the 1 h default that held.
- p2 (resolved): O1's checked-by now allows the quoted escape only for the two tails in `logs.json` and asserts the old sentences are gone.
- p3 (premise, open): R3 is marked settled, but its own residual describes a slow leak. Three opens moved anon 468 to 583 MiB, and spike 4 showed it never returns. From spike idle (about 300 MiB) at about 55 MiB per open, roughly a dozen opens of Services or Cluster Overview over a day reach 1024 MiB. Production idle is higher because the spikes ran no trace or metric ingest. The failure is the one R3 names: an OOM kill stops trace, metric and log ingest. A follow-up that no ticket holds yet does not settle it. Pick one: (a) a spike that answers whether anon plateaus at 1 h, running the 13 panels at least 15 times with realistic gaps (say 1 to 2 minutes) and reporting the highest anon, ideally with the live idle memory of production OpenObserve recorded as the baseline; (b) fold the memory raise into this ticket, since orangepi4a had 680 MB unallocated (spike:openobserve-infra-views/10) and it is a one-line change to `openobserve.hcl`; or (c) an operator acceptance of the residual, cited in R3.

## Notes

The UI may split dashboard queries into time partitions, which the spikes did not exercise. That can only lower the peak, so it is fine to leave to the build. Whether the UI honors `defaultDatetimeDuration` is also left to the build, because the existing files already use that key.
