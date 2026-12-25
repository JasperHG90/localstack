---
type: spike
title: Spike cluster-maintainer-sandbox/3
description: After a Go program gives up internet sockets (seccomp allows socket() only for AF_UNIX), does it still answer HTTP on its open TCP listener and reach an allowed HTTPS host through a CONNECT proxy on a Unix socket, with every other way out refused?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T12:25:26+00:00'
slug: cluster-maintainer-sandbox
n: 3
outcome_written: true
---

# Spike cluster-maintainer-sandbox/3

After a Go program gives up internet sockets (seccomp allows socket() only for AF_UNIX), does it still answer HTTP on its open TCP listener and reach an allowed HTTPS host through a CONNECT proxy on a Unix socket, with every other way out refused?

The command exited 0:

```
uv run python /tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/spike.py
```

## Outcome

Settles risk 3 on the arm64 kernel tested (7.2.12, Landlock ABI 10): the risk does not hold there, as long as Landlock's TCP rules are on as well. The seccomp rule alone leaves a way out.
With Landlock V4 (no TCP port allowed) and a filter written with x/sys, both installed after the listener opened, another container got HTTP 200 from that listener. The program also fetched HTTPS from the allowed host through a CONNECT proxy in a second container, over a Unix socket in a shared volume mounted read-only.
Refused: an unlisted host and a wrong port (403 from the proxy), and direct TCP, a UDP send and a DNS lookup (EPERM). On 8 OS threads started beforehand, IPv4 and IPv6 sockets, exec and a forbidden file were refused too. Of socket families 0 to 63, only AF_UNIX opened. An AF_INET `socketpair` got EPERM and `io_uring_setup` got ENOSYS from our filter (Docker's own profile already refuses io_uring).
**The way out:** `socket()` is not the only source. With seccomp alone, an already open listener or accepted connection could be shut down and connected to another host, by `connect` or by `sendto` with `MSG_FASTOPEN`; all four attempts reached it. Landlock's TCP rules refused all four (EACCES). The full setup also refuses `MSG_FASTOPEN` in seccomp, as a second guard. So the program must refuse to start below Landlock ABI 4, with no best-effort fallback.
Not covered: an internet socket handed over by another process through a Unix socket (SCM_RIGHTS), so only the proxy should share that volume. MPTCP reuse could not be tested, because this kernel has no MPTCP; Go listeners ask for it by default, so turn it off with `SetMultipathTCP(false)`. The `MSG_FASTOPEN` rule was tried with `sendto` only, not `sendmsg` or `sendmmsg`. The filter reads the low half of each argument, so it needs a little-endian CPU, and amd64 would also need an x32 check.
Limits: pure Go build, no cgo or Grafeo; the riscv64 build compiles but did not run; no Nomad, AppArmor or real node; targets were local containers.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/spike.py`, which the command used
- `files/main.go`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/src/main.go`, which the command used
- `files/go.mod`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/src/go.mod`, which the command used
- `files/go.sum`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/src/go.sum`, which the command used
