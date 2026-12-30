---
type: spike
title: Spike macbook-node/3
description: 'The same questions as macbook-node/2, with its check inside the VM repaired: does the VM see any of Nomad''s job files on the Mac?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T13:04:00+00:00'
slug: macbook-node
n: 3
outcome_written: true
---

# Spike macbook-node/3

The same questions as macbook-node/2, with its check inside the VM repaired: does the VM see any of Nomad's job files on the Mac?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/draft/spike/sandbox.sh
```

## Outcome

The VM sees no file of the Mac. It has no mount from it, and Nomad's job folders exist in the VM as empty folders that Docker made, while the Mac held four files there. So root in the VM cannot read the tokens of a native job from its task folder. The price: a container's `/local`, `/secrets` and `/alloc` are empty, and a template reaches it only as environment variables.

`blocked Mac 1934` here is a fault of the test: most likely the listeners left by macbook-node/2 answered the check on the Mac and then expired. macbook-node/4 tests that port with fresh ones.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/sandbox.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/spike/sandbox.sh`, which the command used
- `files/sandbox.nomad.hcl`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/spike/sandbox.nomad.hcl`, which the command used
