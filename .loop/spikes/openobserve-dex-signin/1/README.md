---
type: spike
title: Spike openobserve-dex-signin/1
description: with O2_MAP_GROUP_TO_ROLE=true and OpenFGA, does custom role fulladmin (AllowAll on every resource GET /api/default/resources lists) plus a Vault group fulladmin, through Dex, give the signed-in user 200 on POST users and POST roles, and does granting the same AllowAll set a second time succeed so the push can run on every apply?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T12:44:16+00:00'
slug: openobserve-dex-signin
n: 1
outcome_written: true
---

# Spike openobserve-dex-signin/1

with O2_MAP_GROUP_TO_ROLE=true and OpenFGA, does custom role fulladmin (AllowAll on every resource GET /api/default/resources lists) plus a Vault group fulladmin, through Dex, give the signed-in user 200 on POST users and POST roles, and does granting the same AllowAll set a second time succeed so the push can run on every apply?

The command exited 0:

```
python3 /tmp/claude-1000/s/982613833943/scratchpad/spike-fulladmin/spike3_groups.py
```

## Outcome

**Yes (exit 0).** Same local chain as spike:openobserve-enterprise/10 (OpenObserve Enterprise v1.2.0, Dex v2.44.0, a dev Vault 1.18, OpenFGA v1.23.0 on Postgres 16), with `O2_MAP_GROUP_TO_ROLE=true` and `O2_DEX_NATIVE_LOGIN_ENABLED=true`.

- Root created custom role `fulladmin` and granted AllowAll on all 75 resource types `GET /api/default/resources` lists (`<key>:_all_default`): both 200.
- Granting the same set a second time answered 200, and so did a second `POST /api/default/roles` for `fulladmin`; the stream grant was still there afterwards. A push that runs on every apply is safe.
- With the user in Vault group `fulladmin`, the next Dex sign-in bound them to the role: 200 on POST users and POST roles. The base role still reads `viewer`.
- A user whose groups match no role (`developer` only) signed in as `viewer` with 200 on streams and 403 on POST users.
- Vault group `admin` alone still gives only `viewer`, and a custom role named `admin` is refused (400), as spike 10 found.

This settles risk 1 for the changed plan: the custom role plus the Vault group give full admin rights. Limits: local docker, plain http, invented users.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike3_groups.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-fulladmin/spike3_groups.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-fulladmin/common.py`, which the command used
