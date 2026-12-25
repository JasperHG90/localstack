---
type: spike
title: Spike openviking-semantic-loop/2
description: in OpenViking 0.5.6, where are paid VLM results lost to a lock miss, and does a 30 s bounded wait on the timeout-0 sidecar locks (abstract_overview.py:581, :852) apply as a patch to the v0.5.6-1 image and keep them?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T11:43:27+00:00'
slug: openviking-semantic-loop
n: 2
outcome_written: true
---

# Spike openviking-semantic-loop/2

in OpenViking 0.5.6, where are paid VLM results lost to a lock miss, and does a 30 s bounded wait on the timeout-0 sidecar locks (abstract_overview.py:581, :852) apply as a patch to the v0.5.6-1 image and keep them?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov2/apply_patch_spike.sh
```

## Outcome

Exit 0. A 30 s wait on the two timeout-0 sidecar locks applies with `patch -p1` (dry run, then real) in /app/.venv site-packages of v0.5.6-1, imports with python 3.13, and both sites pass timeout_secs=30.0 (`abstract_overview.py:581` write, `:852` pending snapshot). Waits are async (`pyagfs/async_client.py:512`), so no thread blocks.
Code trace: the job lock is taken first (`semantic_processor.py:673`, `semantic_work.py:53`), before any VLM call; `parent_refresh` and memory messages get no lease (`semantic_lock.py:70`). The overview VLM call (`semantic_executor.py:1688-1696`) comes before the write, whose lock miss at `abstract_overview.py:581` is swallowed (`semantic_executor.py:1721-1738`) or, on the memory path, re-raised (`semantic_processor.py:1199`) and requeued whole (`:883-890`). A recursive job also requeues on a child-dir snapshot miss (`:852`, via `semantic_executor.py:710/857` and scheduler `:164`) after sibling summaries were paid. No lock is split across the calls, so result caching is not needed.
Correction to spike 1: `semantic_processor.py:442` (1.0 s) is the parent-freshness check after the job, caught at `:444` and skipped, not requeued. Nothing paid is lost there. Leave it, because raising it only holds the job's own lease longer.
Deadlock: the waiter holds no path lock when it acquires (owns_lease only when lock is None), and sidecar-lock holders take nothing else while holding. Up to vlm.max_concurrent=4 semantic messages can wait at once (`queue_manager.py:332`).
Limits: the check used a fake agfs, so it did not measure contention. A miss behind another job's tree lease held across its VLM calls (up to 120 s x retries) can still outlast 30 s. That holder rewrites the same sidecars, so the waiting result goes stale anyway. Settles R1: a bounded wait keeps the paid results, with one changed file of +12/-2 lines. The image has no `patch`, so the Dockerfile must apt-install and purge it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/apply_patch_spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov2/apply_patch_spike.sh`, which the command used
- `files/check_patch.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov2/check_patch.py`, which the command used
- `files/keep-paid-results.patch`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov2/keep-paid-results.patch`, which the command used
