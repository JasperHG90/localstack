---
type: spike
title: Spike hermes-forage/5
description: From a container on Docker's default network in the Mac's VM, can forage reach the lab, Hermes's proxies, the sandbox beside it or the metadata address, directly or through /extract?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:30:09+00:00'
slug: hermes-forage
n: 5
outcome_written: true
---

# Spike hermes-forage/5

From a container on Docker's default network in the Mac's VM, can forage reach the lab, Hermes's proxies, the sandbox beside it or the metadata address, directly or through /extract?

The command exited 1:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4.py
```

## Outcome

Risk 4 is real on Docker's default network. The internet works, and the firewall drops the lab (192.168.2.30:4646, 192.168.2.32:22), the Mac's ssh, the VM and the metadata address. Three connections opened that forage should not have:

- 192.168.5.2:1934, Hermes's OpenViking proxy, and 192.168.5.2:1936, its git push proxy. The VM's rules allow both for `docker0`.
- 172.17.0.2:2222, the ssh port of `hermes-runtime`. It is on the same bridge, and that traffic does not pass the rules.

Only a TCP connection was opened. Nothing was sent, so this does not show what the proxies or ssh would accept.

Forage's own `/extract` refused all four private addresses tried (Nomad, OpenViking, metadata, its own port), with and without the browser. That is not enough alone: from reading `app/browser.py`, it checks the address of the page, not the requests that the page's scripts make. That was not run.

The network `ship` would not fix it: its rules allow 1936, and `hermes-ship-runtime` is on it. What the evidence points to is a Docker network of forage's own, with rules that allow the internet and no proxy. That was not tried, because the firewall was not to be changed, so it needs its own check.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py`, which the command used
- `files/lib.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/lib.py`, which the command used
- `files/r4.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r4.py`, which the command used
