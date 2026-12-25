---
type: spike
title: Spike nomad-log-job-label/11
description: With discovery.file feeding loki.enrich (Alloy v1.19.2), do lines appended after startup carry nomad_job on both legs, do unmatched lines pass, is a renamed file picked up quickly, and are lines read before the first file load left unlabelled?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:30:24+00:00'
slug: nomad-log-job-label
n: 11
outcome_written: true
---

# Spike nomad-log-job-label/11

With discovery.file feeding loki.enrich (Alloy v1.19.2), do lines appended after startup carry nomad_job on both legs, do unmatched lines pass, is a renamed file picked up quickly, and are lines read before the first file load left unlabelled?

The command exited 0:

```
python3 /tmp/claude-1000/s/982613833943/scratchpad/live/spike10/r_file_enrich.py
```

## Outcome

Exit 0, local docker, Alloy v1.19.2 with `--stability.level=experimental`. The target file is the poller's own `targets()` output, written tmp-then-rename.

- **Matched lines carry `nomad_job` on both legs.** A line appended 10 s after start carried `nomad_job` in its Loki labels and as an OTLP attribute through `otelcol.receiver.loki`.
- **Unmatched lines pass** without `nomad_job`.
- **A renamed file is picked up fast.** After the file gained a second alloc by rename, that alloc's next line carried its job within 4.4 s, well inside the 15 s `refresh_interval`.
- **Startup gap:** a line already in the log file when Alloy starts is read before discovery.file publishes its first targets, and ships without `nomad_job`. So after each Alloy restart, the lines read in its first moments (the backlog since the last saved position) go unlabelled. They still ship.

Together with spike:nomad-log-job-label/9 (the Task API lists allocs on both podman versions), the poller design has a working source and sink.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r_file_enrich.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike10/r_file_enrich.py`, which the command used
- `files/nomad_alloc_targets.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/nomad_alloc_targets.py`, which the command used
