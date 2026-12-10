---
type: spike
title: Spike openobserve-log-trace-links/1
description: does a trace_id label set by loki.process (stage.json + stage.labels) on Alloy v1.19.2's nomad_alloc path reach OpenObserve Enterprise v1.2.0 as a top-level trace_id column via otelcol.receiver.loki, leaving non-JSON lines and the fanned-out loki.write unchanged?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:03:38+00:00'
slug: openobserve-log-trace-links
n: 1
outcome_written: true
---

# Spike openobserve-log-trace-links/1

does a trace_id label set by loki.process (stage.json + stage.labels) on Alloy v1.19.2's nomad_alloc path reach OpenObserve Enterprise v1.2.0 as a top-level trace_id column via otelcol.receiver.loki, leaving non-JSON lines and the fanned-out loki.write unchanged?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logviews/tl_r2_process.py
```

## Outcome

**R2 does not hold (exit 0): a `trace_id` label from `loki.process` lands as a top-level `trace_id` column, only on the processed path.** Local docker, invented lines. Alloy v1.19.2 ran the `nomad_alloc` file source cut from `alloy.hcl` at HEAD, fanned out three ways: `loki.write "default"` (to a fake Loki that decodes each push), `loki.process` (`stage.json { expressions = { trace_id = "" } }` then `stage.labels { values = { trace_id = "" } }`) into `otelcol.receiver.loki "nomad"`, and a control receiver `nomadraw` with no processing. All went to OpenObserve Enterprise v1.2.0.
- `nomad`: the JSON line with a 32-hex `trace_id` got a top-level `trace_id` column equal to it. `loki_attribute_labels` listed `trace_id` beside task and host. The plain-text line, JSON with no `trace_id`, and JSON with `trace_id` nested under `ctx` all had no `trace_id`. Every body was byte-identical.
- Edge case: JSON with `"trace_id":""` lands with `trace_id = ''`, an empty string rather than null. It is harmless to a link, but a query that filters `trace_id IS NOT NULL` will count it.
- Control `nomadraw`: no `trace_id` column at all. OpenObserve does not lift it out of a JSON body itself, so `loki.process` is what does the work.
- The fake Loki got all 5 lines unchanged, under one label set (alloc_id, filename, host, job, stream, task), with no `trace_id` label and no structured metadata. The fan-out keeps the Loki leg unparsed.
- This settles R2. Limit: one run, 5 lines.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/tl_r2_process.py`: a copy of `/tmp/claude-1000/spike-logviews/tl_r2_process.py`, which the command used
- `files/fake_loki.py`: a copy of `/tmp/claude-1000/spike-logviews/fake_loki.py`, which the command used
- `files/logviews.py`: a copy of `/tmp/claude-1000/spike-logviews/logviews.py`, which the command used
- `files/common.py`: a copy of `/home/vscode/workspace/.loop/spikes/openobserve-logs/7/files/common.py`, which the command used
