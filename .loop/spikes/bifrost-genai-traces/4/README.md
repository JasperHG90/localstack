---
type: spike
title: Spike bifrost-genai-traces/4
description: does an otel plugins entry in config.json (with or without source_of_truth "config.json") turn on Bifrost 2.7.0's otel plugin when the Postgres config store already holds data, what turns it off, and does PUT /api/plugins/otel work?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:56:55+00:00'
slug: bifrost-genai-traces
n: 4
outcome_written: true
---

# Spike bifrost-genai-traces/4

does an otel plugins entry in config.json (with or without source_of_truth "config.json") turn on Bifrost 2.7.0's otel plugin when the Postgres config store already holds data, what turns it off, and does PUT /api/plugins/otel work?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-bifrost3/spike.py
```

## Outcome

Exit 0, 9/9 checks: in Bifrost 2.7.0 an otel `plugins` entry added to config.json turns the plugin on even when the Postgres config store already holds data. Boot A (no entry) sent 0 exports. Boot B (entry added, default source_of_truth) wrote `config_plugins` row `otel|t`, logged "plugin status: otel - active" and sent 1 export as `bf-phase-b`.
What turns it off: removing the entry does not (C kept exporting from the stored row). `enabled: false` in the file does (D: row `otel|f`, 0 exports). `source_of_truth: "config.json"` with `plugins: []` also does (F: row gone, 0 exports). G (`source_of_truth: "config.json"` plus the entry) turned it back on (1 export as `bf-phase-g`).
`PUT /api/plugins/otel` (E) got 403 because no dashboard auth or setup_token was set, so the admin API route was not tested. It is not needed.
This settles risk 2: the Terraform-managed config.json enables the plugin on an existing store, with or without source_of_truth. Turning it off needs `enabled: false` or source_of_truth "config.json", not just deleting the entry. Ran locally on docker with postgres 18.7, a fake upstream and an OTLP sink, one export per boot.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-bifrost3/spike.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-bifrost3/common.py`, which the command used
- `files/fake_openai.py`: a copy of `/tmp/claude-1000/spike-bifrost3/fake_openai.py`, which the command used
- `files/otlp_sink.py`: a copy of `/tmp/claude-1000/spike-bifrost3/otlp_sink.py`, which the command used
