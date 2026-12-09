---
type: spike
title: Spike openobserve-logs/4
description: does Alloy v1.19.2 accept loki.source.journal max_age and loki.source.file tail_from_end, skip old lines on a fresh start, and still send the first lines of a file discovered after start (new allocation, new .stdout.1, renamed .0)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:18:45+00:00'
slug: openobserve-logs
n: 4
outcome_written: false
---

# Spike openobserve-logs/4

does Alloy v1.19.2 accept loki.source.journal max_age and loki.source.file tail_from_end, skip old lines on a fresh start, and still send the first lines of a file discovered after start (new allocation, new .stdout.1, renamed .0)?

The command exited 1:

```
uv run --no-project python -u /tmp/claude-1000/spike-logs-r3/spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-logs-r3/spike.py`, which the command used
