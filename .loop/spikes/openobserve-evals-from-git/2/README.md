---
type: spike
title: Spike openobserve-evals-from-git/2
description: On OpenObserve Enterprise v1.2.0, does an identical PUT of a score config, scorer or eval job bump its version, does GET return the create fields comparably, and how does a real score config change propagate to the scorer and eval job?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:17:42+00:00'
slug: openobserve-evals-from-git
n: 2
outcome_written: true
---

# Spike openobserve-evals-from-git/2

On OpenObserve Enterprise v1.2.0, does an identical PUT of a score config, scorer or eval job bump its version, does GET return the create fields comparably, and how does a real score config change propagate to the scorer and eval job?

The command exited 1:

```
uv run python /tmp/claude-1000/s/490938932223/scratchpad/spike-r1/r1.py
```

## Outcome

This is a broken first run, kept as a record. Use spike 4 instead. The score config PUT answered 422 because its body carried `dataType`, which PUT refuses. It accepts only `name`, `description`, `numericRange`, `categories` and `healthyThreshold`. The script then crashed before it reached the scorer or eval job checks. It did show that GET of a new score config returns the create fields unchanged, as one row. Its throwaway score config was deleted.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1.py`: a copy of `/tmp/claude-1000/s/490938932223/scratchpad/spike-r1/r1.py`, which the command used
