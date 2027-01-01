---
type: spike
title: Spike hermes-jev-approvals/7
description: With a hook that forbids the fallback, does every failure of the decision endpoint, a 402 included, leave the risky command to the operator in Hermes 1.1.2?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:18:33+00:00'
slug: hermes-jev-approvals
n: 7
outcome_written: true
---

# Spike hermes-jev-approvals/7

With a hook that forbids the fallback, does every failure of the decision endpoint, a 402 included, leave the risky command to the operator in Hermes 1.1.2?

The command exited 0:

```
unshare -rnm sh -c 'D=/tmp/claude-1000/s/423458436875/scratchpad; V=/tmp/claude-1000/s/726457985712/scratchpad/spike-r1; ip link set lo up && mount --bind $D/jev-spike-hermes/drive/hosts /etc/hosts && mount --bind $V $V && mount -o remount,ro,bind $V && cd / && python3 -I $D/jev-spike-hermes/drive/r3_all.py $V/venv/bin/python $D/plugins/hermes-jev-approvals/plugin $D/jev-spike-hermes/drive hook'
```

## Outcome

Settles R3 when the plan uses the hook. A small plugin with `transform_api_error_classification`, which returns `should_fallback: False` for the plugin's provider, sent every failure tried to the operator ("escalate"), two calls each, and the chat model got no request: 400, 401, 402, 403, 404, 429, 500, 502, 503, 504, HTML, an answer without results, a refused connection, no DNS name, a hang, no key, and the decision plugin missing. A good answer still gave "approve".

The longest wait was 26.2 s, for an endpoint that hangs.

It replaces the `fallback_chain` entry of spike 5: the plan reviewer found that Hermes skips that entry on a 402 and lets the chat model approve (round 1, finding p1).

Limits: called through `_smart_approve`, outside the gateway, with a made-up endpoint and a chat model that always approves. Not tried: the hook plugin itself missing, which would bring the fallback back.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_all.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/r3_all.py`, which the command used
