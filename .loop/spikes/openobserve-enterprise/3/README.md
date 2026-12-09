---
type: spike
title: Spike openobserve-enterprise/3
description: can OpenObserve Enterprise v1.2.0 (arm64) sign a user in straight through Vault's identity OIDC provider set up like oidc.tf's lab provider, with no Dex, using its O2_DEX_* settings?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:37:34+00:00'
slug: openobserve-enterprise
n: 3
outcome_written: true
---

# Spike openobserve-enterprise/3

can OpenObserve Enterprise v1.2.0 (arm64) sign a user in straight through Vault's identity OIDC provider set up like oidc.tf's lab provider, with no Dex, using its O2_DEX_* settings?

The command exited 1:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent-oidc/spike.py direct
```

## Outcome

**No: pointing OpenObserve straight at Vault fails (exit 1).** The arm64 image `public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0` has no native OIDC setting. Its only SSO settings are `O2_DEX_*`, read as a generic issuer: `O2_DEX_BASE_URL` plus `_AUTH/_TOKEN/_KEYS_EP_SUFFIX`.

What worked against a dev Vault 1.18 set up like oidc.tf's `lab` provider:
- OpenObserve read Vault's discovery and JWKS.
- Vault's authorize step returned a code.
- The browser link reached Vault's UI page, but only through a dot-segment suffix (`/../../../../../ui/vault/identity/oidc/provider/lab/authorize`), because the `/v1` authorize path answers 403 without a token.

Then `/config/redirect` answered **401 "InvalidToken"**. OpenObserve decodes the access_token as a JWT, and Vault's access token is an opaque `hvb.` token.

This rules out a Dex-free setup. On its own it does not settle risk 3. Spike 4 confirms the cause and spike 5 shows the setup that works.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-oidc/spike.py`, which the command used
