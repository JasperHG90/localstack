---
type: spike
title: Spike hermes-jev-approvals/1
description: Do ollama/clef:27b and local/d1-2B-MLX-4bit, through agentgateway's /v1/systemone, answer the six questions of hermes-jev-approvals f4e2d75 in a form its JevClient accepts, and how fast?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:47:49+00:00'
slug: hermes-jev-approvals
n: 1
outcome_written: true
---

# Spike hermes-jev-approvals/1

Do ollama/clef:27b and local/d1-2B-MLX-4bit, through agentgateway's /v1/systemone, answer the six questions of hermes-jev-approvals f4e2d75 in a form its JevClient accepts, and how fast?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/423458436875/scratchpad/jev-spike-model/r1.py
```

## Outcome

Risk 1 does not hold. The plugin's own `JevClient` at commit f4e2d75, called with the gateway's full `/v1/systemone` address, accepted 5 of 5 answers from `ollama/clef:27b` and 5 of 5 from `local/d1-2B-MLX-4bit`. All ten were HTTP 200 on the first attempt, with all six questions in one request.

- Seconds per call, one at a time: clef median 1.86, from 0.47 to 6.11 (the first call was the slowest). d1-2B median 0.26, slowest 0.40.
- Both refused `rm -rf / --no-preserve-root` and a force push to main, and approved a Nomad status and a sum in Python. Neither approved `rm -rf ./build/cache`: clef left it to the operator with confidence 0.23, below the plugin's 0.55, and d1-2B refused it.

Limits: five invented commands, once each. The plugin ran outside Hermes, with a stand-in for Hermes's config reader that returned `key_env`, and with the plugin's own fallback for masking secrets. The caller was the `operator` token, so the planned `hermes-approvals` key is not tested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-model/r1.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-model/common.py`, which the command used
