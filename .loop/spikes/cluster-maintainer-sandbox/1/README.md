---
type: spike
title: Spike cluster-maintainer-sandbox/1
description: Can a static Go program limit itself with Landlock and a no-exec seccomp filter, on all threads, inside a non-root, read-only, cap-drop=ALL Docker container with the default seccomp profile?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:12:02+00:00'
slug: cluster-maintainer-sandbox
n: 1
outcome_written: true
---

# Spike cluster-maintainer-sandbox/1

Can a static Go program limit itself with Landlock and a no-exec seccomp filter, on all threads, inside a non-root, read-only, cap-drop=ALL Docker container with the default seccomp profile?

The command exited 0:

```
uv run python /tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/spike.py
```

## Outcome

Settles risk 1 on the kernel tested: the risk does not hold there. A static Go 1.27.5 program (`CGO_ENABLED=0`), run by Docker 29.9.1 as uid 65532 with `--read-only`, `--cap-drop=ALL`, `no-new-privileges` and the builtin seccomp profile, applied both limits to itself. The kernel offers Landlock ABI 10.
With both on, the main goroutine and 8 OS threads started beforehand all got EACCES on a forbidden file, EPERM on starting a process and EACCES on a TCP port outside the list. An allowed read, a write to `/data` and TCP to the allowed port, dialed by host name, still worked. Control runs with neither or only one limit show which limit causes each refusal.
Landlock worked through go-landlock v0.11.2 `Restrict`, and through the all-threads call that library uses on kernels older than ABI 8 (called directly here, still on the ABI 10 kernel).
riscv64: both libraries compile, but elastic/go-seccomp-bpf v1.6.0 has no riscv64 syscall table, and its arch lookup returns `unsupported arch: riscv64`, so it cannot load a filter there. The 8-instruction filter written with golang.org/x/sys v0.49.0 worked on arm64 and compiles for riscv64. Use that one if riscv64 matters.
Limits: one arm64 OrbStack kernel (7.2.12) without AppArmor. No riscv64 kernel, no Podman (not installed), no Nomad and no real node was tested. A node's kernel must have Landlock enabled, with ABI 4 or newer for the TCP port rule. A cgo build, which Grafeo needs, was not tested (risk 2).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/spike.py`, which the command used
- `files/main.go`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/src/main.go`, which the command used
- `files/go.mod`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/src/go.mod`, which the command used
- `files/go.sum`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/src/go.sum`, which the command used
