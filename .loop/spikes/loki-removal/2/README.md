---
type: spike
title: Spike loki-removal/2
description: can Loki's own static SeaweedFS key (Vault secret/default/loki/seaweedfs) still list, size and delete objects in the loki bucket, so step 3 can empty it without the admin key?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:02:46+00:00'
slug: loki-removal
n: 2
outcome_written: true
---

# Spike loki-removal/2

can Loki's own static SeaweedFS key (Vault secret/default/loki/seaweedfs) still list, size and delete objects in the loki bucket, so step 3 can empty it without the admin key?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-r2/check_loki_key.py
```

## Outcome

Loki's own static key (Vault `secret`, `default/loki/seaweedfs`) still works against SeaweedFS S3 at 192.168.2.29:8333. A recursive list of the `loki` bucket had no errors: **16,482 objects, 1,399,285,741 bytes (1.30 GiB)**, and `mc du` gives the same totals. The key can write and delete: it put the probe `loki-removal-spike-probe` with `mc cp`, stat found it, `mc rm` removed it, and a second stat confirmed it was gone. No Loki object was touched. Listing all buckets shows only `loki` (0 others visible), so the key is scoped to its own bucket. This settles R2: step 3 can empty the bucket with Loki's key and does not need the admin key. Limit: the totals are from 2026-12-11 18:02 UTC, and Loki keeps writing until it is stopped.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_loki_key.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r2/check_loki_key.py`, which the command used
