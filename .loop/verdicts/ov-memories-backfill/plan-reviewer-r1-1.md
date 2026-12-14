---
type: verdict
title: 'Verdict: ov-memories-backfill plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of ov-memories-backfill: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T12:39:52+00:00'
slug: ov-memories-backfill
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: it reuses the push path's sender, runs as a one-shot alloc exec, uses a NATS-KV record and does read-only sends. Two unlisted risks could still break it. First, the chunk size rests on OpenViking's pending threshold instead of on what the extraction model can take in one call (p1). Second, the running consumer's catch-up prune would erase backfill record entries keyed under a mapped prefix, which defeats the rerun guarantee (p2). Both are revisions. Neither means rethinking the plan.

## Checked

- Plan facts. There is one behaviour outcome, O1, which fixes P1 and needs none. The ticket-level depends_on carries the session sender. The touches match the prose. No mismatch.
- The dependency plan ov-memories-from-pushes and its spikes 1, 2 and 4. Spike 1 shows the consumer identity can create and commit entities-only sessions in jasper's tree, which the backfill inherits. Spikes 2 and 4 show URI links form from cited text.
- `record.go`: the record is a NATS KV (`KVRecord`), so a second process writing beside the running consumer is safe. The carryOverMark key starts with NUL, so prune never sees it, and the same pattern would work for chunk keys.
- `catchup.go` prune/forget: it deletes the entries under a prefix that have no bucket object (p2).
- Jobspec `ov-sync-consumer.hcl`: podman driver, scratch image, 128 MB memory, OV token and map file available in the task env. alloc exec of /ov-sync-consumer is workable.
- `ov.conf.json` vlm block: inkling-2-small, timeout 120, max_retries 1 (p1).
- Size arithmetic: 70 KB is about 37k tokens, or about 1.9 bytes per token, so components (465 KB) is about 246k tokens and the full .okf (1 MB) about 530k tokens. This matches the plan.

## Findings

- p1 (premise): no evidence that a session near 150k tokens extracts. The measured case is 37k tokens in 55 s, against a 120 s VLM timeout and a model context window nobody has checked. Spike question: "Against live OpenViking 0.5.6, does one committed entities-only session of about 140k tokens of whole .okf files finish extraction without a VLM timeout or context error? How many VLM calls does it make, and how long do they take?" A cheaper alternative is to drop the cap to the measured size (about 70 KB per session, about 15 sessions in total), which the existing evidence already covers.
- p2 (missing): the plan should say chunk entries go under keys that prune never touches, such as NUL-led keys like carryOverMark or keys outside every mapped prefix. r4 should run a catch-up pass between the two backfill runs, so the test catches an erased entry.

## Notes

These are not findings, just points for the builder.
- The backup folder in a scratch container can only be fetched with `nomad alloc fs` if it is under /alloc or /local, and it is lost when the alloc is replaced. Say where to write it.
- The plan has no restore step. A way back means a manual restore from those files.
- A push session from the consumer can overlap a backfill session, because they are separate processes. The plan accepts merge rewording, so this is fine.
- Record the session id before sending messages, as the push path does, so a crash between create and commit is not sent twice.
