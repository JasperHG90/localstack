---
type: verdict
title: 'Verdict: openobserve-logs plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of openobserve-logs: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T21:29:39+00:00'
slug: openobserve-logs
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round 1 findings are fixed. The plan now builds a batched leg, and spike 6 measured that exact leg (p1). The replay residual now states that alloc lines get read-time timestamps. It is bounded by keeping source names stable and the dependency's durable positions, and it is measured for one node on both OpenObserve (spike 5) and Alloy under its real 128 MiB hard limit (spike 7) (p2). I found no unlisted risk that would break the plan, so the verdict is pass.

## Checked

- Read the revised plan, facts.json (it matches the prose: O1 is a behaviour that ships alone and touches alloy.hcl and its test, O2 is support and needs O1, and every touched file exists), and my round 1 verdict.
- Read the README outcomes for spikes 5, 6 and 7 against R2 and R4. Spike 6 used the planned leg (batch 5s, retry 15m, queue 1000) and covers R2. Spike 7 used a hard 128m cap with both legs, batch max 2000, a 10-minute outage and a full ubuntu-sized replay. It found 0 OOM kills, 0 lines lost and a peak of 111 MiB anon. That settles the Alloy side under the no-oversubscription limit, which .okf/nodes/orangepi4a.md confirms.
- Read deployments/infrastructure/services/alloy.hcl. The source labels `nomad_alloc` and `journal` exist. Neither source has a timestamp stage. The token is read through `local.file`, and the trace path's batch processor matches the planned shape.
- Read the alloy-durable-positions plan. Its O2 keeps positions across re-registration on per-node `alloy_data` volumes, and its first-apply replay goes to Loki only, before this ticket, which is the basis for R3.

## Findings

- p1: resolved. The batch processor is added, and spike 6 measured the built shape: same request rate as spike 2, a 10-minute outage lossless, queue far below 1000.
- p2: resolved. The premise is corrected to read-time timestamps, and the residual is measured instead of accepted by an agent. Spike 5 gives a 999 MiB peak with no OOM. Spike 7 shows Alloy fits 128 MiB through the replay. Both labels are pinned by a test.

## Notes

These are not findings, and none of them would break the plan:
- The one unspiked residual is OpenObserve's margin when a single-node full replay runs beside steady load and traces. Spike 5 left 25 MiB of headroom, so in production an OpenObserve OOM restart is plausible in that case. It needs a lost `alloy_data` volume, and Alloy's 15-minute retry would most likely carry the logs across a restart. Trace batches use the default 5-minute retry. The operator may want to record that with `loopctl plan accept`.
- A future change that replaces all five `alloy_data` volumes at once, such as a for_each key or capability change in the dependency's resource, would replay every node's alloc files together, at roughly twice spike 5's volume. That belongs to whoever changes those volumes, but the observability-pipeline page could say so.
- The resources comment in alloy.hcl still says `memory_max` lets Alloy use more. The plan's O2 docs work could correct it, since this change makes that comment's claim matter.
