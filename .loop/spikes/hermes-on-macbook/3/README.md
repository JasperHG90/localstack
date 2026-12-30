---
type: spike
title: Spike hermes-on-macbook/3
description: Does the amd64 hermes-runtime image take ssh logins and commands under gVisor in the Mac's VM, with keys from the environment and data in a Docker volume?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T15:47:19+00:00'
slug: hermes-on-macbook
n: 3
outcome_written: true
---

# Spike hermes-on-macbook/3

Does the amd64 hermes-runtime image take ssh logins and commands under gVisor in the Mac's VM, with keys from the environment and data in a Docker volume?

The command exited 0:

```
for i in $(seq 40); do ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes localstack@192.168.2.32 '$(ls -d /opt/nomad/lima-*/bin/limactl) shell --workdir /tmp sandbox docker image inspect hermes-runtime:rig >/dev/null 2>&1' && break; sleep 2; done; ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes localstack@192.168.2.32 'bash hermes-rig/runtime.sh'
```

## Outcome

Yes. The image, built for amd64 on the devcontainer, ran under runsc with the job's capabilities. ssh login, commands and `browse` worked, Vault and the Mac's ssh were blocked, and a file in the Docker volume outlived the container. The login shell's environment held no key. Process 1's environment could not be read by the `agent` user, which is why the count there is 0.

The image cannot be built inside the VM: a build under runsc loses what it installs. Build it elsewhere and push it. The keys stay visible to `docker inspect` in the VM.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
