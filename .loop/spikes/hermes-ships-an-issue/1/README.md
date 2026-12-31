---
type: spike
title: Spike hermes-ships-an-issue/1
description: In Hermes 1.1.2, does a webhook run in a second profile use that profile's own terminal section, so that its shell, file tools and execute_code run over SSH and never on the machine Hermes runs on?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T21:03:34+00:00'
slug: hermes-ships-an-issue
n: 1
outcome_written: false
---

# Spike hermes-ships-an-issue/1

In Hermes 1.1.2, does a webhook run in a second profile use that profile's own terminal section, so that its shell, file tools and execute_code run over SSH and never on the machine Hermes runs on?

The command exited 0:

```
unshare -rnm sh -c 'ip link set lo up && mount --bind /tmp/claude-1000/s/726457985712/scratchpad/spike-r1 /mnt && mount -t tmpfs tmpfs /tmp && mkdir -p /tmp/claude-1000/s/726457985712/scratchpad/spike-r1 && mount --bind /mnt /tmp/claude-1000/s/726457985712/scratchpad/spike-r1 && cd / && uv run --no-project --python 3.12 python /tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/drive_r1.py /tmp/claude-1000/s/726457985712/scratchpad/spike-r1'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive_r1.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/drive_r1.py`, which the command used
- `files/fakes.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/fakes.py`, which the command used
- `files/ssh`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/shim/ssh`, which the command used
- `files/__init__.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/plugin/__init__.py`, which the command used
- `files/plugin.yaml`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/plugin/plugin.yaml`, which the command used
