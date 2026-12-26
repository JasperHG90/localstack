---
type: plan
title: 'Plan: cluster-maintainer-older-kernel'
description: Let the cluster maintainer's sandbox refuse outgoing connections with seccomp, so it holds in full on the RISC-V board's Linux 6.6.
slug: cluster-maintainer-older-kernel
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-sandbox
tags:
- plan
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-26T21:20:46+00:00'
---

# cluster-maintainer-older-kernel

## Intent

The operator wants the agents on a RISC-V board, an Orange Pi RV2. Its vendor
kernel is Linux 6.6.63 with Landlock ABI 3. The programs need ABI 4, because
only there can Landlock refuse outgoing TCP, so today they refuse to start on
the board. No newer vendor kernel is installed or known to boot there.

One gap needs ABI 4: a listener that was open before the limits can be
disconnected and then connected to another machine. Seccomp can close it on any
kernel. A filter sees the address length given to `connect`, though not the
address. The kernel wants at least 16 bytes for an IPv4 address and 24 for an
IPv6 one, and a Unix socket address is as long as its path. So the filter
refuses every `connect` of 16 bytes or more, and the proxy's socket moves to a
path short enough to stay under that.

The filter replaces Landlock's TCP rule on every kernel, so a laptop still tests
the limits a node has. Landlock keeps the file limits and needs ABI 3. A program
still refuses to start when any limit cannot be applied. A socket path that is
too long is a clear error at the start.

ADR 0070 requires ABI 4, so a new record replaces it, as a draft for the
operator to accept.

It works when every attack in `just test-sandbox` is refused on the board, by
the riscv64 images, and on the operator's machine.

## Problems

- P1: The programs refuse to start on the RISC-V board, because its kernel has Landlock ABI 3 and the sandbox needs ABI 4.

## Goals

- G1: The same full set of limits holds on the RISC-V board and on the operator's machine.

## Outcomes

### O1: The programs start on a kernel with Landlock ABI 3 and still refuse every outgoing connection
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/sandbox/sandbox.go`, `applications/cluster-maintainer/internal/sandbox/attack/attack.go`, `applications/cluster-maintainer/compose.yaml`
- checked by: the attacks inside the built images, on this machine and on the board, and the filter's test on three architectures
- seen by: operator

### O2: The attacks can be run against another machine's Docker, so the board is tested before it gets a credential
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `applications/cluster-maintainer/images_test.py`, `applications/cluster-maintainer/justfile`, `applications/cluster-maintainer/README.md`
- checked by: a run of the attacks on the board
- seen by: operator

## Could invalidate this plan

- On the board's kernel, some `connect` shorter than 16 bytes still reaches another machine, or the filter breaks the program's own way to its proxy. Settled on the board by spike:cluster-maintainer-older-kernel/1.
