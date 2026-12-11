---
type: spike
title: Spike nomad-log-job-label/1
description: does Alloy v1.19.2 loki.source.file key positions by path plus labels, so adding a nomad_job label replays every file from the top, and does a target that drops out of discovery and returns with the same labels resume or replay?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:37:06+00:00'
slug: nomad-log-job-label
n: 1
outcome_written: true
---

# Spike nomad-log-job-label/1

does Alloy v1.19.2 loki.source.file key positions by path plus labels, so adding a nomad_job label replays every file from the top, and does a target that drops out of discovery and returns with the same labels resume or replay?

The command exited 1:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r2/r2_label_rekey.py
```

## Outcome

Exit 1: the risk is real on both counts. Source at v1.19.2 (`loki/source/internal/positions/positions.go`, `file/tailer.go`) keys positions by `Entry{Path, Labels: labels.String()}`. `Get` returns offset 0 for an unknown key, and `alloy.hcl` does not set `tail_from_end`. The local run with docker `grafana/alloy:v1.19.2` showed the same. (B) Restarting with `nomad_job` added re-sent all 5 lines already shipped, and positions.yml then held two entries for one path: the old `{job="nomad"}` at 85 and the new key at 17. (C) A target that dropped out of discovery while Alloy ran logged "stopped tailing file", and `shouldKeepPosition()` (false unless the component is stopping) deleted its entry. When it came back with the same labels, it re-sent all 7 earlier lines.

So the label rollout replays every targeted file from the top. Under the plan, so does every container that leaves `discovery.docker` and returns (for example, an in-place task restart), even with no label change. The stale old-label entry stays in the file until the log file is deleted. It does no harm.

Limits: one file and docker, not podman. The per-node replay size was not measured, because reading /opt/nomad/data/alloc (root 0711) needs sudo, which was refused. Settles R2: the plan needs a rollout guard, such as `tail_from_end`, or `stage.drop` with `older_than`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_label_rekey.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r2/r2_label_rekey.py`, which the command used
