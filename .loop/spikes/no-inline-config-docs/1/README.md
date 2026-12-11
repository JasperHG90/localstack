---
type: spike
title: Spike no-inline-config-docs/1
description: Does Terraform's jsonencode(jsondecode())/yamlencode(yamldecode()) round-trip keep the meaning of Bifrost's config.json and Hermes's and the registry's YAML?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:19:53+00:00'
slug: no-inline-config-docs
n: 1
outcome_written: false
---

# Spike no-inline-config-docs/1

Does Terraform's jsonencode(jsondecode())/yamlencode(yamldecode()) round-trip keep the meaning of Bifrost's config.json and Hermes's and the registry's YAML?

The command exited 0:

```
uv run --directory cli python /tmp/claude-1000/s/982613833943/scratchpad/spike/roundtrip.py "$PWD"
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/roundtrip.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/roundtrip.py`, which the command used
