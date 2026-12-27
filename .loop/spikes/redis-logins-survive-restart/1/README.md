---
type: spike
title: Spike redis-logins-survive-restart/1
description: Does a login that Vault's Redis plugin made survive a hard kill of Redis when a script saves it to an ACL file, and do a changed admin password, a renewal and a revocation still work?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T03:54:49+00:00'
slug: redis-logins-survive-restart
n: 1
outcome_written: true
---

# Spike redis-logins-survive-restart/1

Does a login that Vault's Redis plugin made survive a hard kill of Redis when a script saves it to an ACL file, and do a changed admin password, a renewal and a revocation still work?

The command exited 0:

```
bash /tmp/claude-1000/s/852205602085/scratchpad/redis-spike/spike.sh
```

## Outcome

Vault 2.2.3 and redis:7-alpine, the versions in use. The plugin never saves a login (its source has no ACL SAVE), so a script does, seven seconds at most after the change here.

- After `docker kill` and a new container on the same volume, the login that Vault made works, still limited to its prefix. Its lease renews.
- The start script takes the admin password from Vault's file: after a change the old one is refused and the saved login still works (the empty answer after "after admin change" is the reply to a GET of a key that the kill deleted).
- A login that Vault revoked stays gone after another kill.
- The file holds hashes only.

A login made less than the save interval before a crash is still lost, and one revoked in that time would come back. Settles risk 1.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/redis-spike/spike.sh`, which the command used
- `files/start.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/redis-spike/start.sh`, which the command used
