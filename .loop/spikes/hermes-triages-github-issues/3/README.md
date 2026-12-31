---
type: spike
title: Spike hermes-triages-github-issues/3
description: In Hermes 1.1.2, can a plugin refuse tools by session in a webhook run, send a draft to Telegram outside the chat's history, and answer a Telegram command from code without a model?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:43:47+00:00'
slug: hermes-triages-github-issues
n: 3
outcome_written: false
---

# Spike hermes-triages-github-issues/3

In Hermes 1.1.2, can a plugin refuse tools by session in a webhook run, send a draft to Telegram outside the chat's history, and answer a Telegram command from code without a model?

The command exited 0:

```
unshare -rn sh -c 'ip link set lo up && uv run --no-project --python 3.12 python /tmp/claude-1000/s/726457985712/scratchpad/spike-r2/drive_r2.py /tmp/claude-1000/s/726457985712/scratchpad/spike-r2'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive_r2.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r2/drive_r2.py`, which the command used
- `files/fakes.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r2/fakes.py`, which the command used
- `files/__init__.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r2/plugin/__init__.py`, which the command used
- `files/plugin.yaml`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r2/plugin/plugin.yaml`, which the command used
