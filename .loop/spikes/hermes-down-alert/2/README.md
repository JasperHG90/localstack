---
type: spike
title: Spike hermes-down-alert/2
description: 'On the live cluster: does OpenObserve hold the running count of each Hermes group and the quiet alert HermesDown, and does Hermes fill in a web form unaided?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T20:42:42+00:00'
slug: hermes-down-alert
n: 2
outcome_written: true
---

# Spike hermes-down-alert/2

On the live cluster: does OpenObserve hold the running count of each Hermes group and the quiet alert HermesDown, and does Hermes fill in a web form unaided?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/downlive.sh
```

## Outcome

Live record for r5, first half. OpenObserve answers with 1 for each of the three groups (hermes/hermes, hermes/tunnel, hermes-runtime/runtime), and none is at 0. HermesDown exists once, is enabled, and was never satisfied; `last_triggered_at` is its last evaluation. Hermes submitted the form, but the script cut its answer after 900 characters, before the values: spike 3 repeats that part. The Mac was not switched off, and no alert was sent to Telegram.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/downlive.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/downlive.sh`, which the command used
