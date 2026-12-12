---
type: spike
title: Spike openobserve-tool-calls/2
description: Can an OpenObserve v1.2.0 realtime pipeline on the traces stream add one execute_tool row per tool call in a Bifrost chat span's gen_ai.output.messages, keeping every span once, so the Session view's tool count reads them?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T10:59:47+00:00'
slug: openobserve-tool-calls
n: 2
outcome_written: false
---

# Spike openobserve-tool-calls/2

Can an OpenObserve v1.2.0 realtime pipeline on the traces stream add one execute_tool row per tool call in a Bifrost chat span's gen_ai.output.messages, keeping every span once, so the Session view's tool count reads them?

The command exited 0:

```
BRANCHES=8 /tmp/claude-1000/s/982613833943/scratchpad/spike/run.sh spike_branches.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/run.sh`, which the command used
- `files/spike_branches.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/spike_branches.py`, which the command used
- `files/spike_pipeline.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/spike_pipeline.py`, which the command used
- `files/tool_call.vrl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/tool_call.vrl`, which the command used
- `files/exp.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/exp.py`, which the command used
- `files/exp_mark.vrl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/exp_mark.vrl`, which the command used
- `files/exp_arr.vrl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/exp_arr.vrl`, which the command used
