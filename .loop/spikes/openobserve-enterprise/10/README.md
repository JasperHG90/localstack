---
type: spike
title: Spike openobserve-enterprise/10
description: with O2_MAP_GROUP_TO_ROLE=true and OpenFGA, does the Vault group admin (through Dex) give OpenObserve Enterprise v1.2.0's built-in admin role, and does a user whose groups match no role still sign in?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T05:36:40+00:00'
slug: openobserve-enterprise
n: 10
outcome_written: true
---

# Spike openobserve-enterprise/10

with O2_MAP_GROUP_TO_ROLE=true and OpenFGA, does the Vault group admin (through Dex) give OpenObserve Enterprise v1.2.0's built-in admin role, and does a user whose groups match no role still sign in?

The command exited 1:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent-fga/spike3_groups.py
```

## Outcome

**No: Vault group `admin` does not give the built-in admin role (exit 1).** The chain matched spike 5 (Dex v2.44.0, then a dev Vault 1.18), with `O2_MAP_GROUP_TO_ROLE=true` and OpenFGA v1.23.0 on Postgres 16.
- A user in groups `admin` and `developer` signed in as an external user with role `viewer` (from `O2_DEX_DEFAULT_ROLE`). That user got 403 on POST users and POST roles.
- A custom role named `admin` cannot exist: root got 400 "Custom role name cannot be empty or standard role".
- Root cannot promote an SSO user by hand: 400 "Updates not allowed with external users".
- What works: root made custom role `fulladmin` with AllowAll on all 75 resource types (`<key>:_all_default`), and the user was added to a Vault group `fulladmin`. On the next sign-in the mapping bound the user to that role, and the session got 200 on POST users and POST roles. The base role still read `viewer`.
- A user in only `developer` (no matching role) signed in as `viewer` with 200 on streams.
No new orgs were made (`_meta` and `default` only), and there were no SQLite or foreign-key errors, only "User not found" lookups before first creation.
Risk 3 is real as worded. The operator can get admin-level rights through Dex only with a non-standard group name and a custom role that root creates over Basic auth. Local docker, plain http, two users.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike3_groups.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-fga/spike3_groups.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-fga/common.py`, which the command used
