---
type: spike
title: Spike hermes-forage/3
description: What does each parallel search and browser page of forage add to its memory under gVisor, and which load fits in 2 GB?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:30:05+00:00'
slug: hermes-forage
n: 3
outcome_written: true
---

# Spike hermes-forage/3

What does each parallel search and browser page of forage add to its memory under gVisor, and which load fits in 2 GB?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r2b.py
```

## Outcome

Within 2 GB, 2 searches and 2 browser pages at once fit, with a peak of 1,712 MB. Peaks of the smaller loads: 1 page 706 MB, 2 pages 1,065 MB, 2 searches 1,693 MB (with the browser of the pages still open). Idle again after about two minutes: 384 MB. A search adds about 380 to 400 MB, because each opens its own browser.

Exit 0 means only that this smaller load fits. It does not settle risk 2, because 4 searches and 2 pages were killed at 2 GB (spike 2).

Estimate, not measured: 4 searches and 2 pages need 2.4 to 2.7 GB, so a cap of 3 GB is the lowest worth trying. The VM has the memory now, but the caps of 12 and 6 GB plus the 2 GB reserve already add up to its 20 GB, so 3 GB has to come from one of them or from a larger VM. To settle it, run spike 2's load with a 3 GB limit. The other way is to keep 2 GB and limit forage to 2 searches at once.

Limits: one run, one heavy page (Wikipedia) and one light one. More pages at once need more: forage allows 5 browser pages in parallel and 20 URLs in one request.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py`, which the command used
- `files/lib.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/lib.py`, which the command used
- `files/r2b.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r2b.py`, which the command used
