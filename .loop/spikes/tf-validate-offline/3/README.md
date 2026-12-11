---
type: spike
title: Spike tf-validate-offline/3
description: When a shared cache entry holds bytes that differ from the lock (a fill cut short by a concurrent run), does the offline -plugin-dir init refuse it, and does the networked TF_PLUGIN_CACHE_DIR init replace it so the next offline init passes?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T17:41:21+00:00'
slug: tf-validate-offline
n: 3
outcome_written: false
---

# Spike tf-validate-offline/3

When a shared cache entry holds bytes that differ from the lock (a fill cut short by a concurrent run), does the offline -plugin-dir init refuse it, and does the networked TF_PLUGIN_CACHE_DIR init replace it so the next offline init passes?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/bin/corrupt_cache.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/corrupt_cache.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/bin/corrupt_cache.sh`, which the command used
