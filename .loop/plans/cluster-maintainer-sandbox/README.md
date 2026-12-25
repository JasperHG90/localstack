---
type: plan
title: 'Plan: cluster-maintainer-sandbox'
description: Build the sandbox into each cluster maintainer program and image, so the same limits hold on a laptop and on a node.
slug: cluster-maintainer-sandbox
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-split
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:08:29+00:00'
---

# cluster-maintainer-sandbox

## Intent

The sandbox is part of the build (operator, 2026-12-25), so what is tested
locally is what gets deployed. Each program limits itself when it starts:
Landlock, the kernel feature with which a process gives up file access, leaves
it only its own settings, certificates and data folder, and a seccomp filter
stops it from starting other programs. Each program ships in its own image,
which runs without root and with a read-only file system.

Landlock cannot limit traffic by host name, and a program can ignore a proxy
setting. So each program opens its listener first and then gives up the right
to create internet sockets. Its only way out is a Unix socket to a small
forward proxy, built here too, that allows a fixed list of hosts per program
and does the name lookups. This needs no gVisor, which has no riscv64 build.

An open listener can still be turned into an outgoing connection, so Landlock
must also refuse every outgoing TCP connection. That takes Landlock ABI 4,
Linux 6.7, and an older kernel is refused, never run with fewer limits. The
listener turns multipath TCP off, and only the proxy shares the socket's
folder. Which candidate nodes have such a kernel is checked before
deployment, the riscv64 board included.

A Landlock rule stays with the file it was made for, so a token file that is
replaced by a rename needs a rule on its folder.

It works when tests inside the built images show that a forbidden file, a new
process and a forbidden host are all refused, and that a program refuses to
start when the kernel cannot apply its limits.

What the spikes fix for the build: write the seccomp filter with
golang.org/x/sys, because elastic/go-seccomp-bpf cannot load one on riscv64.
Open Grafeo with an explicit memory limit, because under Landlock it cannot see
the container's limit and assumes 768 MiB. No riscv64 kernel was tested, so
the deploy ticket checks the board.

## Problems

- P1: Nothing limits what either program can read, start or connect to if its model or a library is turned against it.

## Goals

- G1: A program that is turned against the operator reaches only the files and hosts it needs, wherever the build runs.

## Outcomes

### O1: Each built image refuses files, new processes and direct connections, whatever its program tries
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/cluster-maintainer/internal/sandbox/sandbox.go`, `new:applications/cluster-maintainer/Dockerfile`, `new:applications/cluster-maintainer/internal/diagnostician/graph_grafeo.go`
- checked by: tests run inside the built images that try each forbidden action, a direct dial and a name lookup among them
- seen by: operator

### O2: The proxy passes each program only to the hosts on its own list
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:applications/cluster-maintainer/cmd/proxy/main.go`, `new:applications/cluster-maintainer/internal/api/api.go`
- checked by: a test from inside each image that reaches a listed host and is refused another
- seen by: operator

### O3: A program exits with a clear error when the kernel cannot apply its limits
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:applications/cluster-maintainer/internal/sandbox/sandbox.go`
- checked by: a test that starts a program where Landlock is missing, and one where it is older than ABI 4
- seen by: operator

## Could invalidate this plan

- Landlock and seccomp cannot be applied by a Go program from inside an unprivileged container with the default container profile. Settled on an arm64 kernel by spike:cluster-maintainer-sandbox/1.
- The limits break the Grafeo C library, which starts threads of its own and writes to the data folder. Settled on arm64 by spike:cluster-maintainer-sandbox/2.
- After a program gives up internet sockets it can no longer answer on its open listener, or cannot reach an allowed host through a proxy on a Unix socket. Settled on arm64 by spike:cluster-maintainer-sandbox/3, with the Landlock rule above in place.
