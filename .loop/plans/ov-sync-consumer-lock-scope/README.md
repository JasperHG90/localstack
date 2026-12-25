---
type: plan
title: 'Plan: ov-sync-consumer-lock-scope'
description: Retry an OpenViking lock 409 within seconds instead of deferring the file 15 minutes, and recognize every busy message.
tags:
- plan
slug: ov-sync-consumer-lock-scope
status: draft
epic: null
depends_on:
- ov-sync-consumer-lock-conflict
priority: null
generated:
  by: process:loopctl/2.2.2.dev1+gd84319696
  at: '2026-11-16T09:04:40+00:00'
---

# ov-sync-consumer-lock-scope

Relayed from: ov-sync-consumer-lock-conflict, plan-reviewer finding p1 in plan round 1

## Intent

A 189-file sync took over 20 minutes because writes kept hitting
`HTTP 409: lock acquire timed out`, some for minutes. That run was on
OpenViking 0.4.17 and consumer v0.1.0. The operator's guess (2026-12-13) was
that a folder summary holds a lock on its folder, so writes to other files in
that folder time out.

spike:ov-sync-consumer-lock-scope/1 measured this on the lab's current image,
v0.5.6-3, run locally with stub models. On that image the guess does not
hold. A summary after a write takes Exact locks on its own `.abstract.md` and
`.overview.md` only. Bursts of 12 to 40 files got no 409s, in one folder or
spread over many, with a pool of 1 or 4, while summaries ran. A pool of 4 into
one folder was faster than the same files spread over 12 folders (25 s against
30 s).

A 409 comes from two things. The first is a Tree lock on the folder or an
ancestor: a reindex, a recursive delete, or an image add on its own folder. It
blocks every write under that folder for as long as it is held, 11 to 22 s in
the spike. The second is the same file while its earlier write is still being
processed, for example after the client gave up on it. That held the lock for
31 s. Either way, the consumer defers a 409'd file for 15 minutes (its first
`retryAfter` step), which is far longer than any lock the spike saw. On 0.5.6
the usual 409 text is `resource is busy and cannot be written now` or
`Resource is being processed`. The consumer's busy check matches only
`lock acquire timed out`, so it logs most of these as WARN.

Outcome: a burst whose writes hit a busy lock finishes within about a minute
of the lock clearing, not 15 minutes later, and the consumer counts every
OpenViking lock 409 as busy. The fix direction this suggests, to be planned
when the stub is promoted: retry a lock 409 in-process after a short bounded
wait (seconds, up to about a minute) before falling back to the 15-minute
deferral, and match all three busy messages. Serializing writes per folder or
lowering the pool would not help, because a summary does not lock its folder.

## Problems

- P1: One lock 409 defers a file for 15 minutes, although every lock the spike
  measured cleared in 31 s or less (spike:ov-sync-consumer-lock-scope/1).
- P2: The consumer recognizes only the `lock acquire timed out` 409 as busy.
  On OpenViking 0.5.6, content/write says `resource is busy and cannot be
  written now` and DELETE says `Resource is being processed`, so most busy
  409s are logged as failures (spike:ov-sync-consumer-lock-scope/1).

## Could invalidate this plan

- R1: A folder summary might lock its folder, so that per-folder
  serialization would be the fix. Settled by
  spike:ov-sync-consumer-lock-scope/1: on v0.5.6-3, writes beside a running
  summary all returned 200, and bursts got no 409s without a Tree lock.
- R2: The spike used stub models and a local stack, and did not reproduce
  OpenViking 0.4.17 from the original incident. If the lab still shows long
  folder-wide 409 runs on 0.5.6, look for a Tree lock taker in the lab logs
  (a reindex, a recursive delete, an image add) before building.
