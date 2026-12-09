---
type: spike
title: Spike bifrost-genai-traces/3
description: does an otel plugins entry added to config.json turn on Bifrost 2.7.0's otel plugin when the Postgres config store already holds data, and what turns it off again?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:19:52+00:00'
slug: bifrost-genai-traces
n: 3
outcome_written: true
---

# Spike bifrost-genai-traces/3

does an otel plugins entry added to config.json turn on Bifrost 2.7.0's otel plugin when the Postgres config store already holds data, and what turns it off again?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-bifrost3/spike.py
```

## Outcome

Did not answer the question; exit 1 is the docker host's disk, not Bifrost. This rerun put every writable path on tmpfs (postgres data, Bifrost /app/data) and passed config.json and the helper scripts in through env vars. Postgres 18.7 and both python helpers started, but `docker run` for the Bifrost container failed before boot A: containerd could not create the container's overlay snapshot ("no space left on device"). The docker host had 8 MB free at the start and 1.8 MB after. Even an empty rootfs snapshot needs disk, so tmpfs mounts cannot get around this. No Bifrost boot ran, so risk 2 stays open. The script (phases A to G, including G: `source_of_truth: "config.json"` with the otel entry, and E: `PUT /api/plugins/otel`) is ready to run again once the docker disk has room.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-bifrost3/spike.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-bifrost3/common.py`, which the command used
- `files/fake_openai.py`: a copy of `/tmp/claude-1000/spike-bifrost3/fake_openai.py`, which the command used
- `files/otlp_sink.py`: a copy of `/tmp/claude-1000/spike-bifrost3/otlp_sink.py`, which the command used
