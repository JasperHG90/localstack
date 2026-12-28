---
type: spike
title: Spike message-the-maintainer/1
description: Can agentgateway show the orchestrator one shared token for every caller that has no entry of its own, and the own token for those that have one?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-28T09:49:41+00:00'
slug: message-the-maintainer
n: 1
outcome_written: true
---

# Spike message-the-maintainer/1

Can agentgateway show the orchestrator one shared token for every caller that has no entry of its own, and the own token for those that have one?

The command exited 0:

```
/tmp/claude-1000/s/852205602085/scratchpad/any-caller-spike/run.sh
```

## Outcome

agentgateway v1.8.1, the image the lab runs, offline, with a made-up agent behind it.

One expression in `backendAuth` does it: a map of the callers with a token of their own, and the shared token for any other name. `operator` and `hermes` came through with their own tokens. `github-ci`, `agent` and `OPERATOR` came through with the shared one. The caller's own Authorization header never reached the agent.

Left out: the login. A header stood in for `jwt.gateway_caller`. The live route already checks the Vault token strictly and reads that name from it, and that part does not change. Settles the risk.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/any-caller-spike/run.sh`, which the command used
- `files/peer.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/any-caller-spike/peer.py`, which the command used
- `files/config.yaml`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/any-caller-spike/config.yaml`, which the command used
