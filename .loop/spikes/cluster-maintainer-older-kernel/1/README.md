---
type: spike
title: Spike cluster-maintainer-older-kernel/1
description: With connect limited to addresses under 16 bytes by seccomp and Landlock ABI 3, are all sandbox attacks still refused, and does the way to the proxy still work, on the RISC-V board's Linux 6.6.63 and on this machine?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-26T21:28:12+00:00'
slug: cluster-maintainer-older-kernel
n: 1
outcome_written: true
---

# Spike cluster-maintainer-older-kernel/1

With connect limited to addresses under 16 bytes by seccomp and Landlock ABI 3, are all sandbox attacks still refused, and does the way to the proxy still work, on the RISC-V board's Linux 6.6.63 and on this machine?

The command exited 0:

```
/tmp/claude-1000/s/852205602085/scratchpad/board/spike.sh
```

## Outcome

It holds. All six sandbox test classes pass on the Orange Pi RV2 (Linux 6.6.63-ky, riscv64, Landlock ABI 3) and on the operator's arm64 machine, with the riscv64 and arm64 images built from `files/sandbox.patch`.

- `connect` with 0 to 15 bytes of an IPv4 or IPv6 address never worked on a disconnected listener. `files/probe.py` showed the same on the board without any filter, for TCP and multipath TCP, IPv4 and IPv6: the kernel wants 16 bytes for IPv4 and 24 for IPv6.
- `connect` with 16 bytes or more, and a send with MSG_FASTOPEN, are refused with EPERM.
- The program still reaches its proxy at `/sock/proxy` (a 14-byte address). The socket path may be 12 characters at most.
- The diagnostician's Grafeo memory writes, closes and reopens on the board under the limits.
- Landlock ABI 4 also refused `bind`. The patch refuses it in the filter instead, and nothing the programs do needs it.

This settles risk 1. The RISC-V kernel is no longer untested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/board/spike.sh`, which the command used
- `files/sandbox.patch`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/board/sandbox.patch`, which the command used
- `files/probe.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/board/probe.py`, which the command used
