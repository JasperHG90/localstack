---
type: spike
title: Spike macbook-node/2
description: With a VM that mounts nothing of the Mac, does a container that Nomad starts run on gVisor's kernel, get a Vault secret as an environment variable, reach the Mac on port 1934 only, and leave none of Nomad's job files visible in the VM?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T13:03:58+00:00'
slug: macbook-node
n: 2
outcome_written: true
---

# Spike macbook-node/2

With a VM that mounts nothing of the Mac, does a container that Nomad starts run on gVisor's kernel, get a Vault secret as an environment variable, reach the Mac on port 1934 only, and leave none of Nomad's job files visible in the VM?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/draft/spike/sandbox.sh
```

## Outcome

The container part holds: a container that Nomad starts runs on gVisor's kernel (`4.19.0-gvisor`), gets a Vault value as an environment variable while `/secrets` is empty, reaches the internet and the Mac's port 1934, and reaches neither the Mac's port 1935, its Nomad and SSH, nor Vault, Nomad and OpenViking.

The part `== the VM` is worthless: zsh did not split the command, so nothing ran in the VM. Use macbook-node/3 for it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/sandbox.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/spike/sandbox.sh`, which the command used
- `files/sandbox.nomad.hcl`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/spike/sandbox.nomad.hcl`, which the command used
- `files/sandbox.yaml.j2`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/bootstrap/roles/macos_node/templates/sandbox.yaml.j2`, which the command used
