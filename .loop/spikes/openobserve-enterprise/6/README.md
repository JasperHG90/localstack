---
type: spike
title: Spike openobserve-enterprise/6
description: does OpenObserve Enterprise v1.2.0 reuse its OpenFGA store, model and role bindings across restarts of OpenObserve and of a Postgres-backed OpenFGA v1.23.0?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T05:31:27+00:00'
slug: openobserve-enterprise
n: 6
outcome_written: true
---

# Spike openobserve-enterprise/6

does OpenObserve Enterprise v1.2.0 reuse its OpenFGA store, model and role bindings across restarts of OpenObserve and of a Postgres-backed OpenFGA v1.23.0?

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent-fga/spike1_restart.py
```

## Outcome

**Yes: OpenObserve reuses its store and model, and bindings persist (exit 0, 50/50 checks).** OpenFGA v1.23.0 ran on PostgreSQL 16 after `openfga migrate` (exit 0). On first start OpenObserve made one store, `openobserve`, and wrote model 0.0.63 (79 types). Then it copied its native objects in as tuples (239, then 248 once a role and two users existed).
- The store id and model id stayed the same after an OpenObserve restart, after an OpenFGA restart (OpenObserve left running), and after stopping and starting both. There was always 1 store and 1 model. Tuples grew only by a few system ones (248, 250, 250, 251). Logs said "model already exists & no changes required".
- In every phase, a built-in `viewer` user and a user bound to custom role `reader` (traces:default AllowGet) got 200 on traces search with 1 hit. Both got 403 on DELETE stream, POST users and PUT role. `reader` still listed its user and its permissions.
OpenObserve finds its model through key `/ofga/model` in its own metadata DB, so losing `openobserve_data` while keeping Postgres was not tested. Limits: Postgres 16.14 came from Alpine's package in `alpine:3.20`, because Docker Hub pulls hang on this host. One arm64 dev host, SQLite metadata, local disk. This settles risk 1.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike1_restart.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-fga/spike1_restart.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-fga/common.py`, which the command used
