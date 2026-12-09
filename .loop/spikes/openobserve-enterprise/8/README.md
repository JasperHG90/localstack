---
type: spike
title: Spike openobserve-enterprise/8
description: does the OpenObserve Enterprise v1.2.0 image, started with OpenFGA for the first time on data the open-source v1.2.0 build wrote, keep root as admin, existing users' roles, the traces and the org ingestion token alloy?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T05:33:34+00:00'
slug: openobserve-enterprise
n: 8
outcome_written: true
---

# Spike openobserve-enterprise/8

does the OpenObserve Enterprise v1.2.0 image, started with OpenFGA for the first time on data the open-source v1.2.0 build wrote, keep root as admin, existing users' roles, the traces and the org ingestion token alloy?

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent-fga/spike2_swap.py
```

## Outcome

**Yes: the swap keeps everything checked (exit 0, 19/19 checks).** `openobserve/openobserve:v1.2.0` ran on a named volume (local mode, local disk, SQLite). It made root, a second `admin` user and ingestion token `alloy`, and took two spans. It was stopped cleanly. Then the Enterprise image started on the same volume beside a new Postgres-backed OpenFGA.
- It logged "DB_SCHEMA_VERSION match, skipping db upgrade". It wrote its model (0.0.63) to a new store and migrated native objects into 241 tuples, with no panic.
- Root stayed `root` and the second user stayed `admin`. Both found both spans from before the swap. Both could create a user, list custom roles and create a custom role. Root's native `/auth/login` answered 200.
- Token `alloy` kept its value and stayed enabled. It still ingested (200) and still got 401 on traces search and on GET users.
Limits: local disk, not the SeaweedFS bucket, so S3 object reads after the swap were not covered. One arm64 dev host. Postgres 16.14 came from Alpine's package because Docker Hub pulls hang here. This settles risk 2.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike2_swap.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-fga/spike2_swap.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-fga/common.py`, which the command used
