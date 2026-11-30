---
type: verdict
title: 'Verdict: ov-sync-consumer-catchup-loop plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of ov-sync-consumer-catchup-loop: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T21:22:24+00:00'
slug: ov-sync-consumer-catchup-loop
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Round 1's p1, p2, p4, p5 and p6 are answered. Spike 4 measures what OpenViking does with each type and shows the add's timeout is ignored. Folder names no longer decide anything. The event-path delete is planned and tested. The 2.0 facts now match the prose. Three gaps remain, and two of them are one design gap: the consumer cannot tell which version of a key it already sent. The plan only re-checks presence under the lock. So catch-up winning the lock still lets the event resend (p3), and an error on an update is acked as success with the update lost (p7). A per-version record in the planned KV bucket would close both. The refusal record misses a 5xx that stores nothing (p8). Uploading every non-text type through the in-memory upload path under a 128 MB limit can OOM on a large PDF and turn into a crash loop that re-sends it (p9). None of these calls for a rethink, so the verdict is fail, not reject.

## Checked

- Spike 4 README, stdout and run.json (exit 0): 20 of 22 types accepted with files, the same on retry. A blank csv gets 400 with nothing stored. .DS_Store gets 500 but stores files. The add's timeout is ignored at 5 s and at 120 s. This answers p1's spike question and p4's.
- KV bucket: NATS runs docker.io/nats:2.10-alpine (deployments/infrastructure/services/nats.hcl) with JetStream at 10 GB file and 256 MB memory, and has no auth (docs/reference/nats.md), so the consumer can create a KV bucket the way it creates OV_SYNC. nats.go v1.55 has jetstream KeyValue and Msg.InProgress. Nothing here blocks.
- In-progress acks: handle() in consumer.go blocks in HandleEvent, so the ticker must also run while a worker waits on a key lock that catch-up holds during a slow add. That is a building detail, not a finding.
- Race: catchup.go calls Apply for missing keys, and Apply takes keys.lock(uri) and always sends. The event path never checks what was sent (p3).
- Upload path: openviking.go Upload builds a bytes.Buffer form from a []byte that Apply got from io.ReadAll. The jobspec sets memory = 128 and GOMEMLIMIT 100MiB with POOL_SIZE 4. OV_URL is direct to port 1933, with no proxy timeout in between.
- 2.0 facts: P1-P4 each map to one outcome. O1 can ship alone with today's image routing. O2-O4 need O1 and say so. The touches cover the files the prose changes.

## Findings

- p1 resolved, by spike 4, the refusal record and the blank skip. The gap left over is p8.
- p2 resolved.
- p3 open: only one of the two lock orderings is covered.
- p4 resolved.
- p5 resolved.
- p6 resolved.
- p7 open: after an add error, a listing cannot tell an old version's files from a new one's, so failed updates are acked.
- p8 open: a permanent 5xx that stores nothing still repeats every pass.
- p9 open: every non-text type goes through the buffered upload in a 128 MB task, and an OOM restart re-sends.

## Notes

Can the steady-state test now guard against the bug coming back? Mostly. r1 now has a dotted folder, an extensionless folder, a zip tree, a blank file and a converted PDF, and r3 and r5 cover the ghost and folder rules. The fake still encodes what OpenViking does, so r1 guards only as far as the fake copies spikes 3 and 4. r7's flat ContentWrite and AddResource counts are the real guard against recurrence. r4 should also test catch-up taking the lock first (p3). The ticket does not need a further split: the open findings all sit in O2 and O3, and p3 and p7 share one fix.
