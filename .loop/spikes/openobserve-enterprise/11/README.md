---
type: spike
title: Spike openobserve-enterprise/11
description: does Dex v2.44.0 (arm64) on Postgres with an https issuer, listening on plain http behind a TLS proxy, keep its signing keys across a restart and serve OpenObserve Enterprise v1.2.0's token and JWKS calls through the public https URL, and what does OpenObserve do when Dex rotates keys?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T05:48:19+00:00'
slug: openobserve-enterprise
n: 11
outcome_written: true
---

# Spike openobserve-enterprise/11

does Dex v2.44.0 (arm64) on Postgres with an https issuer, listening on plain http behind a TLS proxy, keep its signing keys across a restart and serve OpenObserve Enterprise v1.2.0's token and JWKS calls through the public https URL, and what does OpenObserve do when Dex rotates keys?

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent-dex/spike.py
```

## Outcome

**Yes (exit 0).** Dex v2.44.0 (linux/arm64) ran on Postgres 16 (`storage.type: postgres`, `ssl.mode: disable`), with issuer `https://dex.test/dex` and plain http on `0.0.0.0:5556`, behind haproxy terminating TLS. OpenObserve Enterprise v1.2.0 made its discovery, token and JWKS calls through `https://dex.test/dex` once a CA bundle (the image's own `/etc/ssl/certs/ca-certificates.crt` plus the spike CA) was mounted over that path. The binary uses rustls-platform-verifier and honors `SSL_CERT_FILE`, which the image already sets. The full Vault, Dex, OpenObserve sign-in passed. A `docker restart` of Dex kept the kid and the `keys` row (same md5), and a second sign-in passed without restarting OpenObserve. Dex RSS: 25-35 MB.

**Rotation catch:** OpenObserve caches JWKS for Dex's `max-age`, which runs until the next rotation (default 6h) with a 120 s floor. It does **not** refetch on an unknown kid. Out-of-schedule rotation (we forced one by setting `next_rotation` in the past and restarting Dex) gave 401 "No matching JWK found for the given kid" until OpenObserve's cached copy expired or it restarted. A scheduled rotation inside the 120 s floor failed the same way, and a sign-in 130 s later passed with no restart.

This settles risk 4. Limits: local docker, invented user, `.test` hosts, one OpenObserve node. Dex caches keys in memory (keyCacher), so editing the DB took a restart to rotate. Losing or recreating the Dex database, or using memory storage, means new keys and up to 6h of failed sign-ins unless OpenObserve is restarted.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-dex/spike.py`, which the command used
