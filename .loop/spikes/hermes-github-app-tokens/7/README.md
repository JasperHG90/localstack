---
type: spike
title: Spike hermes-github-app-tokens/7
description: does a stdlib Python refresher that reads github/token/hermes from Vault keep the shared token file at >= 20 min of life, keep the old token through a Vault outage, and never write its Vault token?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:31:24+00:00'
slug: hermes-github-app-tokens
n: 7
outcome_written: true
---

# Spike hermes-github-app-tokens/7

does a stdlib Python refresher that reads github/token/hermes from Vault keep the shared token file at >= 20 min of life, keep the old token through a Vault outage, and never write its Vault token?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/135819351836/scratchpad/spike-r4b/refresher_spike.py
```

## Outcome

Exit 1 from a harness bug, not from the refresher: the TCP proxy tried to bind port 18420, which the dev Vault on 18419 already holds as its cluster port (listen port + 1). No refresher assertion ran. Says nothing about risk 4. Superseded by the next run with the proxy on another port.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/refresher_spike.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r4b/refresher_spike.py`, which the command used
- `files/github_token_refresher.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r4b/github_token_refresher.py`, which the command used
