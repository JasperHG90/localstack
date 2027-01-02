---
type: spike
title: Spike ship-has-kmctl-and-gate-tools/1
description: Do localstack's gates run and pass in the live ship sandbox under gVisor, with prek, Terraform and Nomad added?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T19:12:20+00:00'
slug: ship-has-kmctl-and-gate-tools
n: 1
outcome_written: false
---

# Spike ship-has-kmctl-and-gate-tools/1

Do localstack's gates run and pass in the live ship sandbox under gVisor, with prek, Terraform and Nomad added?

The command exited 0:

```
ssh -o BatchMode=yes -i /home/vscode/workspace/.ssh/id_rsa localstack@192.168.2.32 '/opt/nomad/hermes/1.1.2/src/.venv/bin/python -' < /var/tmp/spike-gates/drive.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive.py`: a copy of `/var/tmp/spike-gates/drive.py`, which the command used
- `files/inner.sh`: a copy of `/var/tmp/spike-gates/inner.sh`, which the command used
- `files/first_run.sh`: a copy of `/var/tmp/spike-gates/first_run.sh`, which the command used
