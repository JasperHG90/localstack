---
type: spike
title: Spike ov-sync-consumer-lock-scope/1
description: 'on OpenViking v0.5.6-3, which lock makes a write 409 during a sync burst: does a folder summary running after a write block other writes in that folder, or only a tree lock (reindex) or the same file''s own processing, and how do pool size and same-folder vs spread bursts change 409 counts and time?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-13T06:25:57+00:00'
slug: ov-sync-consumer-lock-scope
n: 1
outcome_written: true
---

# Spike ov-sync-consumer-lock-scope/1

on OpenViking v0.5.6-3, which lock makes a write 409 during a sync burst: does a folder summary running after a write block other writes in that folder, or only a tree lock (reindex) or the same file's own processing, and how do pool size and same-folder vs spread bursts change 409 counts and time?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/spike-ls/spike.sh
```

## Outcome

Exit 0. The run used a throwaway local OpenViking v0.5.6-3 (the lab's image) with SeaweedFS, pgvector, a local OIDC issuer and stub models. The stub's chat delay stands in for a slow VLM. All writes went to invented names under `resources/lockspike/`, sent the way the consumer sends them.

**The hypothesis does not hold on 0.5.6.** The folder summary that runs after a write does not lock the folder. While a write's summaries ran (8 s per model call), writes to an existing sibling, a new sibling, a new subfolder and another folder all returned 200. Bursts of 12 files at chat delay 3 s got 0 409s in every case without a reindex: same folder or spread, pool 1 or 4, with or without a write to that folder already running. A pool of 4 into one folder took 25 s, against 30 s for 12 folders and 68 s with a pool of 1. A consumer-shaped burst (40 files, 4 folders, pool 4, 2 starts/s) got 0 409s in 129 s.

**Code at v0.5.6 (upstream 831ad81; Python lines read from the v0.5.6-3 image) agrees.** A write takes an Exact lock on its own file with timeout 0 (`storage/content_write.py:2042-2050`). It holds that lock until the file's processing ends (`storage/queuefs/content_write_processor.py:176-182`, released in the `finally` at `:349` after `wait_for_task_work` at `:268`). Summary sidecars take Exact locks on `.abstract.md`/`.overview.md` only (`storage/abstract_overview.py:581-589`, `:751-753` in the patched image, `:576` and `:744` upstream). An Exact lock conflicts with the same path and with a Tree lock on any ancestor (`crates/ragfs/src/lock/manager/acquire.rs:687-710`). A Tree lock also scans descendants (`:713`). Timeout 0 means one attempt, then `lock acquire timed out` (`crates/ragfs/src/lock/types.rs:272`).

**What does make a 409:**
- A Tree lock on a folder or an ancestor blocks every write under it, at once, for as long as it is held. A `semantic_and_vectors` reindex of the folder held it for its whole run, about 22 s at 8 s per model call. Writes to old and new files in that folder got 409 in 0.0 s. With a reindex running, the 12-file bursts got 13 409s (pool 1) and 44 (pool 4), and the 40-file burst got 11. Each 409'd file waited 11-13 s. This repo calls no reindex. Other Tree takers are a recursive DELETE (`storage/viking_fs/_ops.py:346`), an image add on its own `D/name` (`service/resource_service.py:1671`), skills and TTL.
- The same file while its own write is still being processed. A client that gave up at 3 s, as the consumer does after its 150 s request timeout when the model is slow, then got 21 409s over 28 s. The write's processing held the lock for 31 s. A rewrite sent right after a 200 succeeded, so the lock does not outlive a `wait: true` reply.
- DELETE waits about 10 s and then answers 409 `Resource is being processed`. It did so for a recursive delete of a folder with writes in flight and for a file in a reindexed folder.

**409 wording on 0.5.6:** 92 `resource is busy and cannot be written now` (content/write), 3 `Resource is being processed` (DELETE), 1 `lock acquire timed out after Nms` (an image add onto a busy `D/name`). The consumer marks a 409 as busy only on `lock acquire timed out` (`applications/ov-sync-consumer/internal/consumer/openviking.go:169`), so it logs the common two as WARN. Either way, a failed send goes to `deferSend` (`consumer.go:348`), which defers it 15 minutes (`record.go:45`, `retryAfter[0]`). Every lock in this run cleared in 31 s or less, so one 409 costs a file 15 minutes.

**Limits:** stub models and one local run, with no Redis lock provider. The 2026-11-16 incident ran on OpenViking 0.4.17 and consumer v0.1.0, before the per-key lock. This run does not reproduce that version, so it does not say what held the folder then.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-ls/spike.sh`, which the command used
- `files/drive.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-ls/drive.py`, which the command used
- `files/fake.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-ls/fake.py`, which the command used
- `files/mkconf.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-ls/mkconf.py`, which the command used
