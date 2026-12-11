---
type: spike
title: Spike tf-validate-offline/1
description: Does terraform 1.16.5 init -backend=false -plugin-dir=DIR, with the network cut, install exactly the version and hash a root's lock file pins, and refuse when the pinned version is missing or its bytes differ?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T17:40:22+00:00'
slug: tf-validate-offline
n: 1
outcome_written: false
---

# Spike tf-validate-offline/1

Does terraform 1.16.5 init -backend=false -plugin-dir=DIR, with the network cut, install exactly the version and hash a root's lock file pins, and refuse when the pinned version is missing or its bytes differ?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/bin/fake_lock.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/fake_lock.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/bin/fake_lock.sh`, which the command used
