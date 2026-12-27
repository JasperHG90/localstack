---
type: decision
title: "ADR 0070: Cluster maintainer programs limit themselves with Landlock and seccomp"
description: "Each program gives up files, new processes and internet sockets when it starts, and reaches listed hosts only through a proxy on a Unix socket."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-25T19:34:23Z
status: stable
sources:
  - resource: "applications/cluster-maintainer/internal/sandbox"
  - resource: "applications/cluster-maintainer/cmd/proxy"
  - resource: "applications/cluster-maintainer/Dockerfile"
related:
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0069-the-cluster-maintainer-stands-alone-and-splits-its-agents-by-credential.md
verified:
  - by: human:JasperHG90
    at: 2026-12-25T20:46:07Z
---

# ADR 0070: Cluster maintainer programs limit themselves with Landlock and seccomp

## Context

ADR 0069 gives the two agents separate credentials. Each still reads text that
an attacker may have written, such as log lines and release notes. A program
turned against us could read any file in its container and connect to any host.

ADR 0066 puts Hermes' commands in gVisor. gVisor has no riscv64 build, and these
agents may run on a RISC-V board. The operator also wants to test the same limits
on a laptop that will hold on a node.

### Who this affects

The operator, who picks the node and writes the host lists. Anyone who adds a
file, a host or a program to the cluster maintainer.

## Decision

Each program limits itself when it starts, with two kernel features. Landlock
limits which files it can open and refuses outgoing TCP. A seccomp filter, which
refuses chosen system calls, stops new processes and new internet sockets. The
way out is a proxy in a container of its own, reached over a Unix socket.

The limits are part of the program, so they are the same everywhere.

Node firewall rules would not hold on a laptop and work with addresses, not host
names. A program can ignore a proxy setting. gVisor and Kata list no
riscv64 support.

- A program **MUST** open its listener first, then apply its limits, then do
  everything else.
- A program **MUST** refuse to start when any limit cannot be applied. It
  **MUST NOT** run with fewer.
- The kernel **MUST** offer Landlock ABI 4, which is Linux 6.7. Below that, an
  open listener can be turned into an outgoing connection.
- Each program **MUST** have a proxy of its own with its own host list, and only
  that proxy **MAY** share the socket's folder.
- The container **MUST NOT** hold any other Unix socket. The limits do not cover
  those, so each is a second way out.
- Each `*_FILE` setting **MUST** point into a folder that holds only that
  program's files, because the program may read the whole folder.

## Consequences

### What becomes easier

- `just test-sandbox` attacks the images that get deployed, on any machine with
  Docker and a new enough kernel.
- The node needs no extra runtime.

### What becomes harder

- A new host needs a change to a proxy's list, and a new file needs a folder the
  program may read.
- Each program needs a second container.
- A node with an older kernel cannot run these programs.

### Risks we accept

- The limits were tested on one arm64 kernel. The riscv64 images build, and their
  filter passes in an interpreter, but no riscv64 kernel has applied it.
- The proxy checks the host name, not what is sent. A program can still send data
  to a host on its list.
- A flaw in the kernel itself would get past both features.

## Revisit when

- gVisor supports riscv64, or no RISC-V node is planned.
- A program needs to start other programs.

## Corrections

- 2026-12-26: the Landlock ABI 4 rule is superseded by [ADR 0071](0071-seccomp-alone-keeps-the-cluster-maintainer-from-connecting-out.md).
