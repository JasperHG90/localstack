---
type: spike
title: Spike ship-runs-the-loop/1
description: In a webhook run of Hermes 1.1.2's profile ship, does a delegate_task child stay under our guard, does its result return inside the run, when does on_session_end fire, and do the loop-harness plugin's gates run over the profile's ssh terminal?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T19:02:55+00:00'
slug: ship-runs-the-loop
n: 1
outcome_written: false
---

# Spike ship-runs-the-loop/1

In a webhook run of Hermes 1.1.2's profile ship, does a delegate_task child stay under our guard, does its result return inside the run, when does on_session_end fire, and do the loop-harness plugin's gates run over the profile's ssh terminal?

The command exited 0:

```
unshare -rnm sh -c 'ip link set lo up && cd / && /var/tmp/spike-ship-r1/venv/bin/python /var/tmp/spike-ship-r1/drive/drive.py /var/tmp/spike-ship-r1 /home/vscode/workspace'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive.py`: a copy of `/var/tmp/spike-ship-r1/drive/drive.py`, which the command used
- `files/fakes.py`: a copy of `/var/tmp/spike-ship-r1/drive/fakes.py`, which the command used
- `files/ssh`: a copy of `/var/tmp/spike-ship-r1/drive/shim/ssh`, which the command used
- `files/loopctl_standin.py`: a copy of `/var/tmp/spike-ship-r1/drive/loopctl_standin.py`, which the command used
- `files/__init__.py`: a copy of `/var/tmp/spike-ship-r1/drive/recorder/__init__.py`, which the command used
- `files/plugin.yaml`: a copy of `/var/tmp/spike-ship-r1/drive/recorder/plugin.yaml`, which the command used
