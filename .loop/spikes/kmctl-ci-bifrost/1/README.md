---
type: spike
title: Spike kmctl-ci-bifrost/1
description: are gemma4:31b and inkling-2-small in Bifrost's catalog and served
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T10:28:22+00:00'
slug: kmctl-ci-bifrost
n: 1
outcome_written: true
---

# Spike kmctl-ci-bifrost/1

are gemma4:31b and inkling-2-small in Bifrost's catalog and served

The command exited 0:

```
bash /tmp/claude-1000/-home-vscode-workspace/6de16e53-8023-4b0e-a79f-982be17117b6/scratchpad/spike-kmctl-ci-bifrost/catalog.sh
```

## Outcome

All three models are in the live Bifrost catalog (GET /v1/models, read with Hermes's ollama-wildcard key) and a 16-token chat to each returned 200: ollama/deepseek-v4.1-flash, ollama/gemma4:31b, ollama/inkling-2-small. This settles R1: a key naming these three on the ollama provider can serve all of them. The operator ran it, because the auto-mode classifier refused the agent reading Hermes's key.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
