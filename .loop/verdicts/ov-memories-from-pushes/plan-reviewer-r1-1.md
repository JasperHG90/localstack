---
type: verdict
title: 'Verdict: ov-memories-from-pushes plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of ov-memories-from-pushes: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T12:40:04+00:00'
slug: ov-memories-from-pushes
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

R1 and R2 are settled by spikes 1, 2 and 4. Their evidence answers both risks: the consumer's role can create and commit an entities-only session that lands in jasper's tree, and a link to a URI forms and is cleaned up whether or not the resource exists yet. Two risks the plan does not list could still break it. The manifest takes every .okf/ file, including PNGs and other non-prose files (p1). One session per push has no size bound, though pushes of 200-470 KB of diff are routine here (p2). Neither needs a rethink. Both need the plan revised, and p2 needs a spike first.

## Checked

- Spikes 1 to 4: README outcomes, stdout and run.json. Spike 3 used the wrong endpoint and spike 4 reran it, so R2 rests on spikes 2 and 4, as the plan cites.
- `.github/actions/openviking-sync/sync.py` and `action.yml`. The manifest and sha256 logic exists as described, but there is no GET-before-overwrite step yet and uploads go in batches through `aws s3 cp --recursive`. That is a build detail.
- `applications/ov-sync-consumer/internal/consumer/mapping.go`: `Resolve` does skip `_state/`. Many callers (catch-up's listing, `sameURI`, `mapsTo`, `forget`) rely on its `ok`, so the push route has to stay outside `Resolve`. That is a build detail, and catchup.go is already in touches.
- `record.go`: the Delivery record and pending backoff exist, so they can be reused.
- The repo's own push history (`git log --first-parent main -- .okf`): per-push file counts and diff sizes.
- The `.okf/` file types: 137 md, 5 png, 5 drawio, 10 go, 7 py and others.
- OpenViking 0.5.6 source under tmp/ov-research: extraction batching in `session/extraction_batch.py`. The vlm settings come from `deployments/applications/services/openviking/ov.conf.json`.
- Problems, Goals and Outcomes against the prose: they match. O1 is support for P2, O2 is behaviour for P1 and needs O1, and O3 covers P3.

## Findings

- p1: every .okf/ file except index.md goes into the manifest. That includes binary PNGs, which the drawio export rewrites on each diagram change (this ticket changes data.drawio), plus drawio XML and code. A diff or whole-text message of these is broken or noise. The plan should name which files a manifest takes.
- p2: there is no size bound on a push session. The measured 70 KB took 55 s against a 120 s vlm timeout with 1 retry, while real pushes reach 470 KB. OpenViking batches extraction only under an auto_commit_policy threshold, which the plan does not set. Spike question: does a session of about 250k tokens commit and extract successfully on 0.5.6 as planned, and does a pending_token_threshold make it work? If not, cap and split sessions. This also bounds ov-memories-backfill.

## Notes

These are for building, not findings. Spike 1 shows the client picks the session id (`spike-r1-<n>`). An id derived from the sha makes the eval's r4 case of a crash between create and record hold without a race. Commit returns before extraction ends (a task), so decide whether a push counts as delivered at commit 200 or at task completion. A failed task after commit cannot be retried on the same session.
