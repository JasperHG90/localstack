---
type: spike
title: Spike hermes-github-app-tokens/3
description: does vault-plugin-secrets-github v2.4.0 register by SHA-256 from a plugin_directory in Vault 2.0.3, mount, take a config and a permission set, and survive a non-dev restart and unseal?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:37:30+00:00'
slug: hermes-github-app-tokens
n: 3
outcome_written: true
---

# Spike hermes-github-app-tokens/3

does vault-plugin-secrets-github v2.4.0 register by SHA-256 from a plugin_directory in Vault 2.0.3, mount, take a config and a permission set, and survive a non-dev restart and unseal?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/135819351836/scratchpad/spike-r2/plugin_spike.py
```

## Outcome

Exit 1, a bug in the spike script: it parsed `vault plugin list -detailed -format=json` as a list of dicts. The run stopped after the sha256 registration succeeded. Superseded by spike 4. It does not bear on risk 2.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/plugin_spike.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r2/plugin_spike.py`, which the command used
