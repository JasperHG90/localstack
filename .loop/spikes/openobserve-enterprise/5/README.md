---
type: spike
title: Spike openobserve-enterprise/5
description: can OpenObserve Enterprise v1.2.0 (arm64) sign a user in through Vault's identity OIDC provider (set up like oidc.tf's lab provider) with Dex v2.44 in between as an oidc connector, create the user and map the Vault group claim?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:37:39+00:00'
slug: openobserve-enterprise
n: 5
outcome_written: true
---

# Spike openobserve-enterprise/5

can OpenObserve Enterprise v1.2.0 (arm64) sign a user in through Vault's identity OIDC provider (set up like oidc.tf's lab provider) with Dex v2.44 in between as an oidc connector, create the user and map the Vault group claim?

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent-oidc/spike.py dex
```

## Outcome

**Yes, with Dex between them (exit 0).** The chain is OpenObserve Enterprise v1.2.0, then Dex v2.44.0 (arm64, `oidc` connector), then a dev Vault 1.18 set up like oidc.tf's `lab` provider.

The browser-less flow ran end to end, with no license key:
- `/config/dex_login` sent the browser to Dex, and Dex sent it to Vault's UI authorize page.
- A userpass token at Vault's authorize step returned a code, and Dex's callback sent the browser back to `/config/redirect`.
- OpenObserve answered 302 to `/web/cb`, set the `auth_tokens` session cookie, and created the user as external in org `default` with `O2_DEX_DEFAULT_ROLE` (`viewer`).
- The cookie got 200 on the API.

Group handling:
- With `O2_MAP_GROUP_TO_ROLE=false` (the default), each Vault group in the `groups` claim becomes an org. The user landed in org `developer`, and the first sign-in failed on a SQLite foreign key (exploratory run, not recorded).
- With `O2_MAP_GROUP_TO_ROLE=true`, groups name custom roles. Listing roles or groups then answers 500 without OpenFGA, and `O2_OPENFGA_ENABLED=true` makes startup panic connecting to 127.0.0.1:8080.

This settles risk 3: Vault sign-in works but needs Dex as an extra component. Mapping a Vault group to a role also needs an OpenFGA server. Limits: local docker over plain http, one user and one group, and the Vault UI page step was done by API call.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-oidc/spike.py`, which the command used
