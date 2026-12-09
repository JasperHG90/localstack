---
type: spike
title: Spike openobserve-alloy-traces/1
description: does open-source OpenObserve v1.2.0 have a user role below admin that can ingest OTLP traces over Basic auth, and can its users API create, refuse a duplicate and rotate a password with a random_password-style secret?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T20:57:41+00:00'
slug: openobserve-alloy-traces
n: 1
outcome_written: true
---

# Spike openobserve-alloy-traces/1

does open-source OpenObserve v1.2.0 have a user role below admin that can ingest OTLP traces over Basic auth, and can its users API create, refuse a duplicate and rotate a password with a random_password-style secret?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/257606435861/scratchpad/spike-oo-r1/check_roles.py
```

## Outcome

The `openobserve/openobserve:v1.2.0` image (`build_type: opensource`, local disk) offers one role: `GET /api/default/users/roles` returns only `[{"label":"Admin","value":"admin"}]`. `POST /api/default/users` with body `{email, password, role, first_name, last_name}` gave 200 for `role: admin` and `role: service_account`, 400 "Custom roles not allowed" for editor, user, viewer and member, and 400 "Not allowed" for root. The `service_account` user is stored as `role: admin` and can create and list users, so it is a full admin under another name. A duplicate POST got 400 "User already exists".
Both users got 200 with body `{}` (no rejectedSpans) on an OTLP/HTTP JSON span POST to `/api/default/v1/traces` with Basic auth. No auth and an unknown user both got 401. The spans came back in a traces SQL search.
`PUT /api/default/users/{email}` as root with `{"change_password": true, "new_password": NEW}` got 200. After it the old password got 401 and the new one got 200, so a rerun can rotate the password.
Password rule: 8 to 128 chars with lower, upper, digit and at least one special. A 32-char alphanumeric password got 400. One with `-` as its only special got 200, and so did one with `_` as its only special. So `random_password` needs `special = true`, `override_special = "-_"` and `min_special >= 1`.
Exit 1: risk 1 is real. No role below admin exists in the OSS build, so ingest over Basic auth must use an admin user (a dedicated one is fine). There is no lesser role that can be refused. Ingestion tokens were not tested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_roles.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-oo-r1/check_roles.py`, which the command used
