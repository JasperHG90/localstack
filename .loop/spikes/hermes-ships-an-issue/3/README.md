---
type: spike
title: Spike hermes-ships-an-issue/3
description: Can a second container in the Mac's VM reach the git push proxy and the internet, but not OpenViking's proxy, the LAN or the main sandbox?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T21:15:55+00:00'
slug: hermes-ships-an-issue
n: 3
outcome_written: true
---

# Spike hermes-ships-an-issue/3

Can a second container in the Mac's VM reach the git push proxy and the internet, but not OpenViking's proxy, the LAN or the main sandbox?

The command exited 0:

```
bash /tmp/claude-1000/s/726457985712/scratchpad/shipspike/runprobe.sh
```

## Outcome

Yes. On the live VM, a throwaway container of the image that runs now, on a Docker network of its own with its own firewall table, reached the internet and the git push proxy. It did not reach OpenViking's proxy, the lab's edge, Hermes's webhook port or the ssh port of the main sandbox. The same container on the default bridge reached OpenViking's proxy and the main sandbox's ssh port, so the closed ports are the work of the new rules. The containers that ran before still ran, and the throwaway network was gone.

What the build has to take along:

- The rules that exist fence only `docker0`. A new Docker network has no fence at all, so its rules must be loaded before the network is made.
- Docker's own resolver (127.0.0.11) does not work under gVisor on such a network. Names resolve once the start script writes a nameserver to `/etc/resolv.conf`.
- The VM has 20 GB, and 16 GB of it are reserved for the main sandbox. About 0.9 GB was in use at the time.

Not covered: Nomad starting a container on this network with a published port, and a build in both sandboxes at once.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/probe.sh`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/shipspike/probe.sh`, which the command used
- `files/runprobe.sh`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/shipspike/runprobe.sh`, which the command used
