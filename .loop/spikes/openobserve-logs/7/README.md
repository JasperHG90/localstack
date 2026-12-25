---
type: spike
title: Spike openobserve-logs/7
description: does Alloy v1.19.2 with both legs (loki.write plus otelcol.receiver.loki -> batch 5s/max 2000 -> otlphttp retry 15m queue 1000) stay up under a hard 128 MiB cap at 53 lines/s, through a 10-minute OpenObserve outage, and through a full 631,408-line alloc replay, and what is the smallest cap that does?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T21:27:51+00:00'
slug: openobserve-logs
n: 7
outcome_written: true
---

# Spike openobserve-logs/7

does Alloy v1.19.2 with both legs (loki.write plus otelcol.receiver.loki -> batch 5s/max 2000 -> otlphttp retry 15m queue 1000) stay up under a hard 128 MiB cap at 53 lines/s, through a 10-minute OpenObserve outage, and through a full 631,408-line alloc replay, and what is the smallest cap that does?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logs-cap/cap_test.py
```

## Outcome

**R4's Alloy residual does not hold (exit 0): Alloy with both legs stayed up under a hard 128 MiB cap through all three phases, with and without `GOMEMLIMIT=110MiB`, and lost no line.** Local docker, invented data. Four Alloy v1.19.2 containers ran side by side, identical except the cap: 128m, 128m with GOMEMLIMIT, 192m, 256m (swap = memory, `--restart unless-stopped`). Each source fanned out to `loki.write` (a fake Loki push endpoint that answers 204) and to the planned leg (`otelcol.receiver.loki`, batch `timeout = "5s"`, `send_batch_max_size = 2000`, otlphttp with `stream-name`, retry 15m, queue 1000). Each Alloy got the full 53 lines/s: (a) 8 min normal, (b) 10 min with OpenObserve stopped, then 3 min after the restart, (c) a 631,408-line, 203 MB, 36-file alloc replay dropped into its alloc dir while the steady load went on.
- **All four configs: 0 OOM kills (cgroup `oom_kill` 0, `OOMKilled` false, no `oom`/`die` docker event), RestartCount 0, no Alloy error or warn lines, no failed enqueue or send.** Found once each in OpenObserve per Alloy: 25,404 phase-a lines, 41,327 phase-b lines, 668,012 phase-c lines (replay plus steady). **0 lost, 0 duplicates.** The fake Loki took 5,051 pushes, 437 MB.
- Peak anonymous memory (cgroup `memory.stat` anon, sampled every few seconds): **128m: 111 MiB; 128m with GOMEMLIMIT: 107 MiB**; 192m: 156; 256m: 143. The peak came from the outage flush (up to 240 queued batches), not from the replay: under 128m the replay held anon at about 83 to 89 MiB. Alloy grows into whatever cap it gets, so the 128m run held about 17 MiB of headroom at its peak sample. `memory.peak` sat at the cap in every config because it counts page cache. VmHWM (167 to 201 MiB) is above the cap because it counts file-mapped pages, so it does not measure the cap.
- Limits: one run on an x86 dev host with no CPU cap (the nodes are ARM boards with `cpu = 200`). The fake Loki answers at once, so a slow or down Loki, which makes `loki.write` hold batches, was not tested. Sampling can miss a short peak, but the oom_kill counter and RestartCount would show any kill. OpenObserve had 3 GiB here, so this says nothing about its margin (that is spike 5). `stdout.txt` was cut to its last 20,000 characters, and the per-config summary at its end is complete.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/cap_test.py`: a copy of `/tmp/claude-1000/spike-logs-cap/cap_test.py`, which the command used
- `files/alloyleg.py`: a copy of `/tmp/claude-1000/spike-logs-cap/alloyleg.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-cap/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-cap/common.py`, which the command used
