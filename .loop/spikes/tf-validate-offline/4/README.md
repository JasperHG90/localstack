---
type: spike
title: Spike tf-validate-offline/4
description: With no lock file (as in a fresh worktree, where deployments/.gitignore drops it), does a networked init with TF_PLUGIN_CACHE_DIR still fill the cache, and does the next lock-less -plugin-dir init then pass with the network cut?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T17:42:01+00:00'
slug: tf-validate-offline
n: 4
outcome_written: false
---

# Spike tf-validate-offline/4

With no lock file (as in a fresh worktree, where deployments/.gitignore drops it), does a networked init with TF_PLUGIN_CACHE_DIR still fill the cache, and does the next lock-less -plugin-dir init then pass with the network cut?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/bin/nolock_fill.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/nolock_fill.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/bin/nolock_fill.sh`, which the command used
