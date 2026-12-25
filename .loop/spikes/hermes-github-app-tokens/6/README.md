---
type: spike
title: Spike hermes-github-app-tokens/6
description: what lease (duration, renewable) does a vault-plugin-secrets-github v2.4.0 token read get in Vault 2.0.3, does mount tune shorten it and revoke the token at lease end, and how much life does Nomad 2.0.4's consul-template v0.42.0 leave the token in the rendered file?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:27:27+00:00'
slug: hermes-github-app-tokens
n: 6
outcome_written: true
---

# Spike hermes-github-app-tokens/6

what lease (duration, renewable) does a vault-plugin-secrets-github v2.4.0 token read get in Vault 2.0.3, does mount tune shorten it and revoke the token at lease end, and how much life does Nomad 2.0.4's consul-template v0.42.0 leave the token in the rendered file?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/135819351836/scratchpad/spike-r4/lease_spike.py
```

## Outcome

Exit 1: the risk is real. Dev Vault 2.0.3 with plugin v2.4.0, pointed through `base_url` at a fake GitHub API that mints tokens with `expires_at` 3600 s out (no real App). A read of `github/token/hermes` returns `lease_duration=3600, renewable=false`, and `vault lease renew` fails with "lease is not renewable". The source agrees: client.go sets `TTL: time.Until(expires_at)` and backend.go has no `Renew`. No setting makes the read leaseless.
- Mount tune can only make it worse. `max_lease_ttl=30m` caps the lease at 1800 s. With `max_lease_ttl=20s`, Vault revoked the token at GitHub (`DELETE /installation/token`) at +20.0 s, so a capped lease also kills the token early. `default_lease_ttl=10m` changes nothing (3600 s).
- Source only: consul-template v0.42.0 (pinned in Nomad v2.0.4 go.mod) fetches a non-renewable secret again at lease × U(0.85, 0.95), with `lease_renewal_threshold` fixed at 0.90. Nomad's client `template` block does not expose that key. `vault_default_lease_duration` (default 5m) applies only to leaseless secrets.
- Worst case, the rendered token has N = 3 min left (5% of 60 min, at most 9). Any mount cap shrinks that: 30m gives 1.5 min. Respawning hermes's MCP server with `max_lifetime_seconds` ≤ 120 keeps 1 min spare, but only while each Vault re-fetch succeeds on time. A failed re-fetch that `vault_retry` is still retrying leaves an expiring token in the file.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/lease_spike.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r4/lease_spike.py`, which the command used
