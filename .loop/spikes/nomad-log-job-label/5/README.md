---
type: spike
title: Spike nomad-log-job-label/5
description: Is 127.0.0.1:2375 free on all five nodes, and which podman version and socket access does each node have?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:58:39+00:00'
slug: nomad-log-job-label
n: 5
outcome_written: true
---

# Spike nomad-log-job-label/5

Is 127.0.0.1:2375 free on all five nodes, and which podman version and socket access does each node have?

The command exited 0:

```
for h in firebat@192.168.2.30 raspberry@192.168.2.47 radxa@192.168.2.50 localstack@192.168.2.46 orangepi@192.168.2.29; do echo "== $h"; ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=5 $h 'echo listeners_on_2375=$(ss -ltnH "sport = :2375" | wc -l); podman --version; ls -l /run/podman/podman.sock 2>&1; echo podman.socket=$(systemctl is-active podman.socket)' 2>&1; done
```

## Outcome

Exit 0, read-only over ssh as each node's normal user.

- **Port 2375 is free on all five nodes.** `ss -ltn` shows no listener on 2375.
- **Two podman versions are in use.** firebat, raspberry (ubuntu) and radxa run podman 4.9.3. localstack (jetson) and orangepi run 3.4.4. The plan and spike:nomad-log-job-label/3 assumed 3.4.4 everywhere. Spike 3 covered 3.4.4 locally, so 4.9.3 must be checked at rollout or on radxa.
- **The socket is root-only.** `podman.socket` is active on every node. A normal user cannot even list `/run/podman/podman.sock`, so the directory is root-only. That matches spike 3: the proxy must run as root.

Settles the node half of R5. Together with spike:nomad-log-job-label/3 (local half: run as root, allow `networks` with a `/v1.NN/` prefix regex, everything else refused), R5 is settled. One caveat remains: the 4.9.3 nodes are not yet proven.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
