---
type: verdict
title: 'Verdict: ov-sync-consumer-v0-2-2 plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of ov-sync-consumer-v0-2-2: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-02T15:19:33+00:00'
slug: ov-sync-consumer-v0-2-2
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. The two lines it bumps are the only
places that name the image tag. The build recipe reads the tag from those
lines. The source has changed only by the logging commit since v0.2.1.

## Checked

- Only two files name the image tag, both lines the plan touches:
  `deployments/applications/services.tf:716` and
  `deployments/infrastructure/services.tf:651`. Nothing else under
  `deployments/`, and no jobspec, names `ov-sync-consumer:v0.2.x`.
- The Go module has no version constant to keep in step. The build recipe
  (`applications/ov-sync-consumer/justfile`) reads the tag from the
  applications root's `ov_sync_consumer_image` line, and `_check-tag` refuses
  to build when the infrastructure root names another tag. So the operator
  edits both lines first, then runs `just release`. That matches the plan's
  order ("builds and pushes before the apply").
- Since v0.2.1 (set in 1690fa45), the only commit under
  `applications/ov-sync-consumer` is 082b800b, the logging change. So v0.2.2
  ships only what the intent says. The jobspecs have not changed since then,
  so the image needs no new env or template input.
- Docs name v0.2.1 only as history (`docs/reference/nats.md:58,71`,
  `.okf/components/ov-sync-consumer.md:252`). That stays true after the bump,
  and none of it is under `deployments/`, so eval r1 is not affected.
- The 2.0 facts match the prose: one problem, one goal, one behaviour outcome
  whose `touches` are the two files.

## Findings

None.

## Notes

For the operator, not a finding: changing the receiver's image changes a
task in the seaweedfs group, so Nomad replaces the whole seaweedfs alloc and
S3 drops briefly during the apply. Every receiver bump does this, and eval r3
already expects that job to change.
