---
type: spike
title: Spike postgres-dynamic-credentials/4
description: on Bifrost 2.7.0, can a Vault-minted Postgres user with ALTER ROLE ... SET ROLE "<owner>" start against tables the owner already owns, land migrations on the owner, keep store state, fall back to itself after RESET ROLE / DISCARD ALL, and be dropped by lease revoke while Bifrost holds sessions?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:33:44+00:00'
slug: postgres-dynamic-credentials
n: 4
outcome_written: false
---

# Spike postgres-dynamic-credentials/4

on Bifrost 2.7.0, can a Vault-minted Postgres user with ALTER ROLE ... SET ROLE "<owner>" start against tables the owner already owns, land migrations on the owner, keep store state, fall back to itself after RESET ROLE / DISCARD ALL, and be dropped by lease revoke while Bifrost holds sessions?

The command exited 0:

```
/tmp/claude-1000/s/982613833943/scratchpad/pdc/spike/failmode4.sh /tmp/claude-1000/s/982613833943/scratchpad/pdc/backups/bifrost-20261212T192452Z.dump /home/vscode/workspace
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/failmode4.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/pdc/spike/failmode4.sh`, which the command used
