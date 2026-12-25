---
type: spike
title: Spike ov-memories-from-pushes/1
description: with a token from identity/oidc/token/openviking-ov-sync-consumer, does OpenViking 0.5.6 accept a self-only entities session (create, message, commit, task) and write its entity memories under viking://user/jasper/memories/entities and nowhere else?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:43:29+00:00'
slug: ov-memories-from-pushes
n: 1
outcome_written: true
---

# Spike ov-memories-from-pushes/1

with a token from identity/oidc/token/openviking-ov-sync-consumer, does OpenViking 0.5.6 accept a self-only entities session (create, message, commit, task) and write its entity memories under viking://user/jasper/memories/entities and nowhere else?

The command exited 0:

```
uv run python /tmp/claude-1000/s/325877320613/scratchpad/spike-r1/r1.py
```

## Outcome

With a token minted from `identity/oidc/token/openviking-ov-sync-consumer` (claims `ov_account: lab`, `ov_user: jasper`), OpenViking 0.5.6 returned 200 for create session (self on, peer off, `memory_types: ["entities"]`, working memory off), add message and commit. The task completed in 20 s with `memory_write: 1`.
The memory diff was under `viking://user/jasper/sessions/<sid>/`, and its one write was an add at `viking://user/jasper/memories/entities/software/spike_r1_marker_otter.md`. There were 0 writes outside jasper's entities tree and 0 unrelated memories modified. The marker was deleted (200), and a search afterwards found 0 marker hits.
This settles R1: the consumer's identity can send and commit push sessions, and the memories land in jasper's tree, not an agent space.
Limits: the operator's Vault login minted the token (admin can read the path), so its `sub` is the operator's entity, not the job's. The role template is static, so every other claim matches what the job gets. The memory body did not repeat the cited resource URI as text. This spike did not check whether a link to it formed (that is R2's question).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1.py`: a copy of `/tmp/claude-1000/s/325877320613/scratchpad/spike-r1/r1.py`, which the command used
