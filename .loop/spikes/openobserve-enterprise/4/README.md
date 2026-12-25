---
type: spike
title: Spike openobserve-enterprise/4
description: is Vault's opaque (hvb.) access_token the only thing stopping OpenObserve Enterprise v1.2.0 signing in straight through Vault's OIDC provider? (diagnostic proxy swaps in the id_token)
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:37:37+00:00'
slug: openobserve-enterprise
n: 4
outcome_written: true
---

# Spike openobserve-enterprise/4

is Vault's opaque (hvb.) access_token the only thing stopping OpenObserve Enterprise v1.2.0 signing in straight through Vault's OIDC provider? (diagnostic proxy swaps in the id_token)

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent-oidc/spike.py swap
```

## Outcome

**Yes: the opaque access token is the only blocker (exit 0).** This is a diagnostic run, not a setup to deploy. It uses the same direct setup as spike 3. A host proxy posing as `vault` swapped Vault's `hvb.` access_token for the id_token.

With that one change, sign-in completed:
- OpenObserve returned 302 to `/web/cb` with an `auth_tokens` cookie.
- It created `jasper@example.com` as an external user in org `default` with role `viewer`.
- The cookie got 200 on `/api/default/streams`.

Vault's claims (email, groups) and its signing are fine. The access token's format is what breaks direct sign-in. Vault has no setting to issue JWT access tokens, so a direct setup still needs something in between (Dex, spike 5).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-oidc/spike.py`, which the command used
