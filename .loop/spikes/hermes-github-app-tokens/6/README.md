---
type: spike
title: Spike hermes-github-app-tokens/6
description: what lease (duration, renewable) does a vault-plugin-secrets-github v2.4.0 token read get in Vault 2.0.3, does mount tune shorten it and revoke the token at lease end, and how much life does Nomad 2.0.4's consul-template v0.42.0 leave the token in the rendered file?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:27:13+00:00'
slug: hermes-github-app-tokens
n: 6
outcome_written: false
---

# Spike hermes-github-app-tokens/6

what lease (duration, renewable) does a vault-plugin-secrets-github v2.4.0 token read get in Vault 2.0.3, does mount tune shorten it and revoke the token at lease end, and how much life does Nomad 2.0.4's consul-template v0.42.0 leave the token in the rendered file?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/135819351836/scratchpad/spike-r4/lease_spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/lease_spike.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r4/lease_spike.py`, which the command used
