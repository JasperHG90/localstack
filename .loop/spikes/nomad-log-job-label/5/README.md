---
type: spike
title: Spike nomad-log-job-label/5
description: Is 127.0.0.1:2375 free on all five nodes, and which podman version and socket access does each node have?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:58:27+00:00'
slug: nomad-log-job-label
n: 5
outcome_written: false
---

# Spike nomad-log-job-label/5

Is 127.0.0.1:2375 free on all five nodes, and which podman version and socket access does each node have?

The command exited 0:

```
for h in firebat@192.168.2.30 raspberry@192.168.2.47 radxa@192.168.2.50 localstack@192.168.2.46 orangepi@192.168.2.29; do echo "== $h"; ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=5 $h 'echo listeners_on_2375=$(ss -ltnH "sport = :2375" | wc -l); podman --version; ls -l /run/podman/podman.sock 2>&1; echo podman.socket=$(systemctl is-active podman.socket)' 2>&1; done
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
