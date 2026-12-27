---
type: spike
title: Spike redis-logins-survive-restart/1
description: Does a login that Vault's Redis plugin made survive a hard kill of Redis when a script saves it to an ACL file, and do a changed admin password, a renewal and a revocation still work?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T03:54:24+00:00'
slug: redis-logins-survive-restart
n: 1
outcome_written: false
---

# Spike redis-logins-survive-restart/1

Does a login that Vault's Redis plugin made survive a hard kill of Redis when a script saves it to an ACL file, and do a changed admin password, a renewal and a revocation still work?

The command exited 0:

```
bash /tmp/claude-1000/s/852205602085/scratchpad/redis-spike/spike.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/redis-spike/spike.sh`, which the command used
- `files/start.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/redis-spike/start.sh`, which the command used
