---
type: spike
title: Spike hermes-forage/11
description: With the new firewall rules loaded before forage's Docker network is made, does a container on it reach only the internet and DNS, and does its port, published as Nomad does it, answer from the Mac itself?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:37:47+00:00'
slug: hermes-forage
n: 11
outcome_written: true
---

# Spike hermes-forage/11

With the new firewall rules loaded before forage's Docker network is made, does a container on it reach only the internet and DNS, and does its port, published as Nomad does it, answer from the Mac itself?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4c.py
```

## Outcome

Yes, all of it holds. This settles risk 4, and replaces the open point of spike 10.

In a running VM, the new rules were loaded first, with `forage0` in the forward, input and output chains, and then the network was made. The container on it, with its own `/etc/resolv.conf`, reached the internet by name and by address. These were all dropped: 192.168.5.2 on ports 1934, 1936 and 22, a container on `docker0` and one on `ship0`, the VM on both its addresses, the lab's Nomad, the Mac's LAN address, and stand-ins for the metadata address and a 10.x address. The stand-in listeners and both containers were checked to answer first.

Its port answered from the Mac's own loopback after 0.3 s, and did not answer on the Mac's LAN address. It was published as Docker shows it for `hermes-ship-runtime`: on 127.0.0.1, for TCP and UDP. Docker's own rules were left as they were, so the missing answer in spike 10 came from that script, which had just cleared them and restarted the container.

Limits: a throwaway VM from `sandbox.yaml.j2` (4 processors, 3 GB), deleted afterwards. The container was a small Python one under gVisor, started with Docker and not by Nomad, and not forage's image. The run without rules is in spike 10. Not tested: IPv6, UDP other than DNS, and connections from the sandboxes to forage.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4c.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4c.py`, which the command used
- `files/r4c_vm.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4c_vm.py`, which the command used
