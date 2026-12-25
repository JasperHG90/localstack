---
type: spike
title: Spike hermes-github-app-tokens/1
description: does vault-plugin-secrets-github v2.4.0 register by SHA-256 from a plugin_directory in Vault 2.0.3, mount, take a config and a permission set, and survive a non-dev restart and unseal?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:37:27+00:00'
slug: hermes-github-app-tokens
n: 1
outcome_written: true
---

# Spike hermes-github-app-tokens/1

does vault-plugin-secrets-github v2.4.0 register by SHA-256 from a plugin_directory in Vault 2.0.3, mount, take a config and a permission set, and survive a non-dev restart and unseal?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/135819351836/scratchpad/spike-r2/plugin_spike.py
```

## Outcome

Exit 1, caused by the test key and not the plugin. `openssl genrsa` on OpenSSL 3 writes PKCS8, and `github/config` refuses that with a 400, "key is not a PEM formatted RSA private key". Every other step passed: register by sha256, mount, permission set, and restart with unseal. Superseded by spike 4, which used a PKCS1 key (`-traditional`). It shows that the config wants a PKCS1 PEM, which is the format GitHub hands out for App keys.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/plugin_spike.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r2/plugin_spike.py`, which the command used
