---
type: spike
title: Spike loki-removal/3
description: Does anything besides Alloy read or write Loki (repo references, live Consul services or Nomad jobs naming loki/3100, or query requests in Loki's own logs over the last 7 days)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:05:49+00:00'
slug: loki-removal
n: 3
outcome_written: true
---

# Spike loki-removal/3

Does anything besides Alloy read or write Loki (repo references, live Consul services or Nomad jobs naming loki/3100, or query requests in Loki's own logs over the last 7 days)?

The command exited 1:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/check_loki_readers.py
```

## Outcome

Exit 1. Superseded by spike:loki-removal/4. This run filtered Loki's logs on `nomad_job = 'loki'`, which only exists since 2026-12-11 11:50Z, so it saw about 6 h (10,392 lines) and missed the Grafana-era queries. Checks 1 and 2 match run 4 (0 unexpected repo refs, 0 other Consul consumers). It found the same single query request at 2026-12-11T11:52:51Z.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_loki_readers.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/check_loki_readers.py`, which the command used
