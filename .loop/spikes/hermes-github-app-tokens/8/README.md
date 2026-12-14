---
type: spike
title: Spike hermes-github-app-tokens/8
description: does a stdlib Python refresher that reads github/token/hermes from Vault keep the shared token file at >= 20 min of life, keep the old token through a Vault outage, and never write its Vault token?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:37:49+00:00'
slug: hermes-github-app-tokens
n: 8
outcome_written: true
---

# Spike hermes-github-app-tokens/8

does a stdlib Python refresher that reads github/token/hermes from Vault keep the shared token file at >= 20 min of life, keep the old token through a Vault outage, and never write its Vault token?

The command exited 0:

```
uv run --python 3.13 python -I /tmp/claude-1000/s/135819351836/scratchpad/spike-r4b/refresher_spike.py
```

## Outcome

Exit 0. The claim holds. Setup: dev Vault 2.0.3 with plugin v2.4.0, a fake GitHub API minting tokens that live 90 s, and the refresher (`files/github_token_refresher.py`, stdlib only, run on Python 3.13.16) with its margin cut to 30 s (1200 s in the real job) and a 3 s poll. It ran under its own policy-limited Vault token, read from a token file. Over 343 one-second samples (3.8 token lifetimes), the file outside outages never held under 30.2 s of life (assertion: at least margin minus poll), and 6 tokens were minted and all 6 appeared in the file.
- Two 20 s outages, each over a refresh window: Vault stopped with SIGSTOP (reads hang, 3 s timeout) and connections refused. In both, the file kept the previous token, was never empty or missing, and never expired (lowest life left 9.5 s). A new token arrived 1.0 s and 3.0 s after Vault came back. Hung reads queued while Vault was stopped minted no extra tokens.
- The Vault token appeared in neither the shared dir nor the refresher's output, and no GitHub token appeared in the output. The file holds one line, mode 0644, and no temp files were left behind.
- Settles risk 4 for the refresher design. Limits: scaled timings, no Nomad (nothing renewed or swapped the Vault token, though the refresher re-reads the file on every call), and an outage longer than the margin still leaves an expired token. Copy the refresher from `files/` for the build.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/refresher_spike.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r4b/refresher_spike.py`, which the command used
- `files/github_token_refresher.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r4b/github_token_refresher.py`, which the command used
