---
type: spike
title: Spike hermes-github-app-tokens/8
description: does a stdlib Python refresher that reads github/token/hermes from Vault keep the shared token file at >= 20 min of life, keep the old token through a Vault outage, and never write its Vault token?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:37:36+00:00'
slug: hermes-github-app-tokens
n: 8
outcome_written: false
---

# Spike hermes-github-app-tokens/8

does a stdlib Python refresher that reads github/token/hermes from Vault keep the shared token file at >= 20 min of life, keep the old token through a Vault outage, and never write its Vault token?

The command exited 0:

```
uv run --python 3.13 python -I /tmp/claude-1000/s/135819351836/scratchpad/spike-r4b/refresher_spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/refresher_spike.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r4b/refresher_spike.py`, which the command used
- `files/github_token_refresher.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r4b/github_token_refresher.py`, which the command used
