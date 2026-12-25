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

Landlock cannot limit traffic by host name. Each image therefore reaches the
network only through a small forward proxy, built here too, that allows a
fixed list of hosts per program. This needs no gVisor, which has no riscv64
build.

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

### O1: Each built image refuses files, new processes and hosts outside its own list
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/cluster-maintainer/internal/sandbox/sandbox.go`, `new:applications/cluster-maintainer/Dockerfile`
- checked by: tests run inside the built images that try each forbidden action
- seen by: operator

### O2: A program exits with a clear error when the kernel cannot apply its limits
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:applications/cluster-maintainer/internal/sandbox/sandbox.go`
- checked by: a test that starts a program where Landlock is unavailable
- seen by: operator

## Could invalidate this plan

- Landlock and seccomp cannot be applied by a Go program from inside an unprivileged container with the default container profile. Settled on an arm64 kernel by spike:cluster-maintainer-sandbox/1.
- The limits break the Grafeo C library, which starts threads of its own and writes to the data folder. Settled on arm64 by spike:cluster-maintainer-sandbox/2.
