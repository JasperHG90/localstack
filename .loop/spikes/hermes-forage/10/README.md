---
type: spike
title: Spike hermes-forage/10
description: Does a Docker network of forage's own, with a firewall chain that allows only the internet, refuse Hermes's proxies, the sandboxes, the VM, the lab and the metadata address, and still give DNS and a loopback port?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:31:18+00:00'
slug: hermes-forage
n: 10
outcome_written: true
---

# Spike hermes-forage/10

Does a Docker network of forage's own, with a firewall chain that allows only the internet, refuse Hermes's proxies, the sandboxes, the VM, the lab and the metadata address, and still give DNS and a loopback port?

The command exited 1:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4b.py
```

## Outcome

**The rules hold. One part was not shown: that the port answers on the Mac's own loopback.** Run in a throwaway VM on the Mac (4 processors, 3 GB), made from `sandbox.yaml.j2` and deleted afterwards. The container was a small Python one under gVisor, not forage's image.

With the new chain, the internet and DNS worked, and every private target was dropped: 192.168.5.2 on ports 1934, 1936 and 22, a container on `docker0` and one on `ship0`, the VM on both its addresses, the lab's Nomad, the Mac's LAN address, and stand-ins for the metadata address and a 10.x address. It was the same after a restart of the VM.

The refusals come from the rules. With no rules, and Docker's own separation of networks off, all of these opened except the lab's Nomad, which answered "refused" instead of being dropped. So its packets got out too, but why it refused is not known: the Mac itself can open that port.

The script's exit 1 has two causes:

- It wanted "open" for the lab's Nomad without rules.
- The Mac got no answer on the published port. It asked once, right after the script had cleared Docker's rules and restarted the container, so this shows nothing either way. Inside the VM the port answered, before and after the VM's restart. `hermes-ship-runtime`, on a network of its own in the live VM, does answer on the Mac's loopback (checked by hand).

What the plan needs:

- **Load the rules before making the network.** With the network there and today's rules, the container reached both proxies, the VM and the metadata stand-in.
- **Add `forage0` to all three chains.** Without it in `output`, the published port did not answer inside the VM.
- **Write `/etc/resolv.conf` in the container's command**, as `hermes-ship-runtime.hcl` does. Without that, no name resolved.

The live VM needs no rebuild: here the rules were loaded and the network made in a running VM, and both survived a restart. From reading the role, a playbook run alone does not do it either, because a changed `sandbox.yaml` does not reach a VM that exists. It takes the steps by hand in `.okf/nodes/macbook.md`, or a new task in the role.

This settles risk 4 except for the Mac's loopback, which the first deploy has to check. Not tested: IPv6, UDP other than DNS, and connections from the sandboxes to forage.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4b.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4b.py`, which the command used
- `files/r4b_vm.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4b_vm.py`, which the command used
