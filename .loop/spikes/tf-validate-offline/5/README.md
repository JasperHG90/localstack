---
type: spike
title: Spike tf-validate-offline/5
description: If a networked init fills a private staging cache and each complete provider directory is then renamed into the shared -plugin-dir, does a failed fill leave nothing shared, and does a lock-less root then init offline from the shared dir?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T17:44:51+00:00'
slug: tf-validate-offline
n: 5
outcome_written: false
---

# Spike tf-validate-offline/5

If a networked init fills a private staging cache and each complete provider directory is then renamed into the shared -plugin-dir, does a failed fill leave nothing shared, and does a lock-less root then init offline from the shared dir?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/bin/staged_fill.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/staged_fill.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/bin/staged_fill.sh`, which the command used
