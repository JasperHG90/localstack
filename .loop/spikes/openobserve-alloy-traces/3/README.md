---
type: spike
title: Spike openobserve-alloy-traces/3
description: does OpenObserve v1.2.0 OSS offer an ingest-only credential (user passcode or org ingestion token) that can POST OTLP traces but not search, delete streams, manage users or log in, and can it be minted, read back, rotated and disabled over the API?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:07:47+00:00'
slug: openobserve-alloy-traces
n: 3
outcome_written: true
---

# Spike openobserve-alloy-traces/3

does OpenObserve v1.2.0 OSS offer an ingest-only credential (user passcode or org ingestion token) that can POST OTLP traces but not search, delete streams, manage users or log in, and can it be minted, read back, rotated and disabled over the API?

The command exited 0:

```
uv run --no-project python -I /tmp/claude-1000/s/257606435861/scratchpad/spike-oo-r1b/check_ingest_creds.py
```

## Outcome

Yes: v1.2.0 OSS has ingest-only credentials. Both the "passcode" (`GET/PUT /api/default/passcode`) and a named org ingestion token (`POST /api/default/ingestion-tokens {"name":...}`, value `o2oi_...`) got 200 on an OTLP trace POST (spans timestamped now) and 401 on traces `_search`, GET and POST users, DELETE of a traces stream, GET and PUT passcode, and `/auth/login`. Source agrees: `src/api/common/src/auth/validator.rs` accepts an `o2oi_` value only when `ingestion_routes::is_ingestion_allowed(method, path)` matches, and the same applies to a regular user's static token. A service account token is not narrow: it searched, listed users and deleted a stream.
The passcode is not per user. It is the org's `default` ingestion token: root and the admin user got the same value, any admin's PUT rotates it for everyone, it ignores the Basic username, and it survives a password change and deleting the user. Rotation does work: the old value got 401 and the new one 200.
A named token suits a script better. Root (or any admin) creates it over the API, and `GET /api/default/ingestion-tokens` returns the full value later, so Terraform over SSH can read it into Vault. A duplicate name gets 400. The username is ignored, and the token is scoped to its org (`/api/other/v1/traces` got 401). PATCH `{"enabled":false}` gives 401 and re-enabling gives 200. It outlives the admin who created it. There is no rotate and no delete (DELETE got 405), so rotating means creating a new name and disabling the old one.
This settles risk 1: ingest no longer needs an admin login. Limit: local disk image only, one run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_ingest_creds.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-oo-r1b/check_ingest_creds.py`, which the command used
