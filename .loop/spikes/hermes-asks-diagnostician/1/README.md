---
type: spike
title: Spike hermes-asks-diagnostician/1
description: Does Hermes 0.23.4's A2A client keep its call on the token sidecar, and which sidecar setting makes it?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T05:56:00+00:00'
slug: hermes-asks-diagnostician
n: 1
outcome_written: true
---

# Spike hermes-asks-diagnostician/1

Does Hermes 0.23.4's A2A client keep its call on the token sidecar, and which sidecar setting makes it?

The command exited 0:

```
D=$(mktemp -d) && sed 's#file: /secrets/token#file: /tmp/token#' deployments/applications/services/agentgateway/token_proxy.yaml > $D/t.yaml && cd $D && uv run -q --with pyyaml python /tmp/claude-1000/s/852205602085/scratchpad/a2a-rec/spike.py t.yaml /tmp/claude-1000/s/852205602085/scratchpad/hermes-src
```

## Outcome

Hermes 0.23.4's own client code (source of tag v0.23.4), the real sidecar image 1.8.1 with token_proxy.yaml, and a made-up agent that refuses a call without the token.

- As it is: the card is read with the token, then the call goes to the address on the card without one. 401.
- With agentgateway's `a2a: {}` policy, on the whole route or on a route of its own for `/a2a/`: the card's address becomes the sidecar's, and the call completes with the token.
- With a 404 for the card: works too, because the client falls back to the configured address.

The plan takes the `a2a` policy on a route of its own, so model calls keep their route. Left out: TLS to the gateway, which the fake does not have. Settles risk 1.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/a2a-rec/spike.py`, which the command used
