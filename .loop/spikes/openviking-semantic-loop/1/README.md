---
type: spike
title: Spike openviking-semantic-loop/1
description: in OpenViking v0.5.6, what keeps enqueuing Semantic jobs with no new input, why do jobs requeue, and does ov.conf have a switch to stop upward re-summarisation?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T11:32:39+00:00'
slug: openviking-semantic-loop
n: 1
outcome_written: true
---

# Spike openviking-semantic-loop/1

in OpenViking v0.5.6, what keeps enqueuing Semantic jobs with no new input, why do jobs requeue, and does ov.conf have a switch to stop upward re-summarisation?

The command exited 1:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov1/ov_semantic_loop.sh
```

## Outcome

Read from the v0.5.6 image code; nothing ran against the live server. No self-feeding path exists: writing `.overview.md`/`.abstract.md` fires only the TTL hook (`ttl/wiring.py:68`). The processor's one producer enqueues one non-recursive `parent_refresh` per finished directory job (`storage/queuefs/semantic_processor.py:471-482`, called at `:856`). It climbs to `viking://user/jasper` (stop set `:421-426`).
The climb continues whenever the regenerated abstract's sha256 differs (`storage/abstract_overview.py:632`), which an LLM rewrite nearly always does. Folders of 32 entries or fewer always refresh now (`semantic_ops/freshness_policy.py:53`). So each change costs one overview call and its embeddings per ancestor. That is bounded by depth, with no cycle in this code.
Requeues come from `LockAcquisitionError` (`semantic_processor.py:883-890`, lock wait 1.0 s at `:442`) and from the open circuit breaker (`:615-626`). Either one re-enqueues the whole message, so its VLM calls run again. A lock miss on the sidecar write (`abstract_overview.py:581-582`, timeout 0) comes after the VLM call, and `semantic_executor.py:1730-1738` swallows it, so that call is wasted.
No config switch: `SemanticConfig` (`openviking_cli/utils/config/parser_config.py:688-725`) has no key for propagation, recursion or lock timeouts. Only `overview_sample_limit` and `freshness_refresh_ratio` dampen wide folders. Risk 1 is real, and the fix needs a patch in the derived image.
Limit: observer Total = pending + processing + in-memory processed (`queue_observer.py:46`, `named_queue.py:126`). So +9 in 5 min means 9 new enqueues (2 requeues and about 7 parent refreshes). 14 h of that is too much for 20 inputs times depth unless a large pending backlog survived the restart (the queue is durable) or a producer outside OpenViking core exists. The code cannot tell these apart. The live pending count and logs can.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/ov_semantic_loop.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov1/ov_semantic_loop.sh`, which the command used
