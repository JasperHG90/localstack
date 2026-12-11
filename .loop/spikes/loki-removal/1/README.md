---
type: spike
title: Spike loki-removal/1
description: can Loki's own static SeaweedFS key (Vault secret/default/loki/seaweedfs) still list, size and delete objects in the loki bucket, so step 3 can empty it without the admin key?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:02:47+00:00'
slug: loki-removal
n: 1
outcome_written: true
---

# Spike loki-removal/1

can Loki's own static SeaweedFS key (Vault secret/default/loki/seaweedfs) still list, size and delete objects in the loki bucket, so step 3 can empty it without the admin key?

The command exited 1:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-r2/check_loki_key.py
```

## Outcome

First run, which I replaced with spike 2. Auth and the list worked (16,482 objects, 1,399,285,741 bytes), but the probe upload through `mc pipe` failed: SeaweedFS answered "Content-Md5 you specified did not match". That is a quirk of the streamed upload path, not a permission refusal. Nothing was written, so the remove found no object. Spike 2 uploads the probe with `mc cp` from a file and settles R2. Do not cite this run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_loki_key.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r2/check_loki_key.py`, which the command used
