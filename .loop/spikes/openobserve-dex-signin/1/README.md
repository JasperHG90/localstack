---
type: spike
title: Spike openobserve-dex-signin/1
description: with O2_MAP_GROUP_TO_ROLE=true and OpenFGA, does custom role fulladmin (AllowAll on every resource GET /api/default/resources lists) plus a Vault group fulladmin, through Dex, give the signed-in user 200 on POST users and POST roles, and does granting the same AllowAll set a second time succeed so the push can run on every apply?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T12:43:50+00:00'
slug: openobserve-dex-signin
n: 1
outcome_written: false
---

# Spike openobserve-dex-signin/1

with O2_MAP_GROUP_TO_ROLE=true and OpenFGA, does custom role fulladmin (AllowAll on every resource GET /api/default/resources lists) plus a Vault group fulladmin, through Dex, give the signed-in user 200 on POST users and POST roles, and does granting the same AllowAll set a second time succeed so the push can run on every apply?

The command exited 0:

```
python3 /tmp/claude-1000/s/982613833943/scratchpad/spike-fulladmin/spike3_groups.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike3_groups.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-fulladmin/spike3_groups.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-fulladmin/common.py`, which the command used
