---
type: spike
title: Spike hermes-github-app-tokens/5
description: in hermes-agent v0.23.4, can the github MCP server (server-github) and git/gh pick up a GitHub token that changes hourly without restarting the hermes task, and does /opt/data/.env override it?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:38:46+00:00'
slug: hermes-github-app-tokens
n: 5
outcome_written: true
---

# Spike hermes-github-app-tokens/5

in hermes-agent v0.23.4, can the github MCP server (server-github) and git/gh pick up a GitHub token that changes hourly without restarting the hermes task, and does /opt/data/.env override it?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/135819351836/scratchpad/spike-r1/check_rotation.py /tmp/claude-1000/s/135819351836/scratchpad/spike-r1/src/hermes2 /tmp/claude-1000/s/135819351836/scratchpad/spike-r1/src/srvgh
```

## Outcome

Exit 0, read from source (hermes-agent v0.23.4, server-github 2025.4.8) plus live git/gh/node runs with fake tokens. **git:** a credential helper that runs `cat` on a token file gave the new value on each `git credential fill`. **gh:** a wrapper that sets `GH_TOKEN` from the file inside the child did the same, and it has to be done that way, because hermes always strips `GH_TOKEN` from terminal children and `env_passthrough` cannot add it back (`tools/environments/local_env_policy.py:639`). The hermes image also has no gh (git only). **MCP:** server-github reads `process.env` on each request, but hermes renders `${VAR}` once at discovery. An `sh -c 'export GITHUB_PERSONAL_ACCESS_TOKEN="$(cat FILE)"; exec npx ...'` command passes hermes's MCP entry validator, and with `max_lifetime_seconds` hermes recycles the stdio child and respawns it on the next call, so each spawn reads the current file. Only the MCP subprocess restarts, not the task.
Ruled out: a loopback proxy for MCP. server-github has no GITHUB_API_URL/host override (api.github.com is hardcoded 36 times), so a proxy would need TLS MITM.
Trap: the gateway reloads `/opt/data/.env` on every turn with override=True (`gateway/run.py:1568`, `hermes_cli/env_loader.py:798`), so a token copied there at prestart replaces the env token in os.environ on every turn. Keep the GitHub token out of `.env`.
This settles risk 1. Limits: the recycle and the validator were checked by reading the code and calling the validator. No real hermes gateway ran. `max_lifetime_seconds` has to stay below the time a token has left when the file is read.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_rotation.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r1/check_rotation.py`, which the command used
