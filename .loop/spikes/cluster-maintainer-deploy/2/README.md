---
type: spike
title: Spike cluster-maintainer-deploy/2
description: Can a systemd forwarder on the RISC-V board reach a container on an internal Docker network and refuse every machine but one?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-26T21:42:37+00:00'
slug: cluster-maintainer-deploy
n: 2
outcome_written: true
---

# Spike cluster-maintainer-deploy/2

Can a systemd forwarder on the RISC-V board reach a container on an internal Docker network and refuse every machine but one?

The command exited 0:

```
/tmp/claude-1000/s/852205602085/scratchpad/board/forward.sh
```

## Outcome

Yes to both. A systemd socket with `IPAddressDeny=any` and `IPAddressAllow=<one address>` and `systemd-socket-proxyd` reach a container by its fixed address on an internal Docker network. The allowed machine got an HTTP answer (404, from the fakes server), and the other timed out. Swapping the allowed address swapped the results, so the limit is what decides.

The container stays on the internal network alone, so it gains no way out. This settles the forwarder risk.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/forward.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/board/forward.sh`, which the command used
