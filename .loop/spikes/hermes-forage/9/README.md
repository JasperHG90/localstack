---
type: spike
title: Spike hermes-forage/9
description: Does a Docker network of forage's own, with a firewall chain that allows only the internet, refuse Hermes's proxies, the sandboxes, the VM, the lab and the metadata address, and still give DNS and a loopback port?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:37:49+00:00'
slug: hermes-forage
n: 9
outcome_written: true
---

# Spike hermes-forage/9

Does a Docker network of forage's own, with a firewall chain that allows only the internet, refuse Hermes's proxies, the sandboxes, the VM, the lab and the metadata address, and still give DNS and a loopback port?

The command exited 1:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4b.py
```

## Outcome

No answer to the question: the setup of the throwaway VM hung again at "Docker answers", this time for 20 minutes. Spikes 10 and 11 have the result.

Worth knowing on its own: a new VM from `sandbox.yaml.j2`, made smaller, hung in both spike runs, where nothing else connected to it. Started by hand from the same text it became ready three times out of three, each time in the same second as a first `limactl shell` into it. In the third of these, Docker had already been up for more than two minutes while Lima still waited. So Lima's own check seems to hang until something else connects. The cause was not found.

If a rebuild of the live VM hangs at that step, try `limactl shell sandbox true` first. That was not tested on the live VM.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4b.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4b.py`, which the command used
- `files/r4b_vm.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4b_vm.py`, which the command used
