---
type: spike
title: Spike tf-validate-offline/3
description: When a shared cache entry holds bytes that differ from the lock (a fill cut short by a concurrent run), does the offline -plugin-dir init refuse it, and does the networked TF_PLUGIN_CACHE_DIR init replace it so the next offline init passes?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T17:41:27+00:00'
slug: tf-validate-offline
n: 3
outcome_written: true
---

# Spike tf-validate-offline/3

When a shared cache entry holds bytes that differ from the lock (a fill cut short by a concurrent run), does the offline -plugin-dir init refuse it, and does the networked TF_PLUGIN_CACHE_DIR init replace it so the next offline init passes?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/bin/corrupt_cache.sh
```

## Outcome

A cached hashicorp/null 3.2.4 binary cut to 1000 bytes was refused by the offline `-plugin-dir` init (hash mismatch with the lock). The networked init with `TF_PLUGIN_CACHE_DIR` then succeeded and replaced the entry, and the next offline init passed. A cache entry broken by two runs filling at once costs one networked init and never validates against wrong bytes. This settles R3.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/corrupt_cache.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/bin/corrupt_cache.sh`, which the command used
