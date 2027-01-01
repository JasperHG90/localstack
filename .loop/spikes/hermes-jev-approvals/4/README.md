---
type: spike
title: Spike hermes-jev-approvals/4
description: In Hermes 1.1.2 with the plugin jev-approvals, who decides about a risky command when the decision endpoint is down, slow or refuses, and how long does that take?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:56:19+00:00'
slug: hermes-jev-approvals
n: 4
outcome_written: true
---

# Spike hermes-jev-approvals/4

In Hermes 1.1.2 with the plugin jev-approvals, who decides about a risky command when the decision endpoint is down, slow or refuses, and how long does that take?

The command exited 1:

```
unshare -rnm sh -c 'D=/tmp/claude-1000/s/423458436875/scratchpad; V=/tmp/claude-1000/s/726457985712/scratchpad/spike-r1; ip link set lo up && mount --bind $D/jev-spike-hermes/drive/hosts /etc/hosts && mount --bind $V $V && mount -o remount,ro,bind $V && cd / && python3 -I $D/jev-spike-hermes/drive/r3.py $V/venv/bin/python $D/plugins/hermes-jev-approvals/plugin $D/jev-spike-hermes/drive plan'
```

## Outcome

R3 holds: when the decision endpoint is down or slow, Hermes's chat model decides, and its "approve" runs the command without a question. Real Hermes 1.1.2 (commit d8778557) and the plugin at f4e2d75b, called through `_smart_approve`, with a made-up HTTPS endpoint and a chat model that always says APPROVE.

- **The chat model decided ("approve")** when the endpoint refused the connection (11 s), had no DNS name (11 s), or answered 503 (12 s, after 9 tries) or 429 (7 s, 6 tries), and when it did not answer within the time limit.
- **Longest wait for a fallback: 80 s**, for an endpoint that hangs. The plugin gives up after 25 s, and Hermes tries it three times. The time of a slow chat model comes on top.
- **The operator was asked ("escalate")** on 403, on 404 and on a 200 without answers. The chat model got no request.
- **Slow bytes:** an endpoint that sent one byte each 5 s was still believed after 46 s, because the plugin's time limit is per read. That "approve" came from the decision model, so it is no fallback, but the wait has no firm limit.

The plugin's pages say that a failure always goes to the operator. In this Hermes that is not so. Spike 5 tests what stops it.

Limits: one call per case, on Linux, and not against the lab's gateway. 401, 502 and 504 were not run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/r3.py`, which the command used
