---
type: decision
title: "ADR 0071: Seccomp alone keeps the cluster maintainer from connecting out"
description: "The sandbox refuses a connect to an address of 16 bytes or more, so Landlock ABI 3 is enough."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-26T21:32:42Z
status: stable
sources:
  - resource: "applications/cluster-maintainer/internal/sandbox"
  - resource: "applications/cluster-maintainer/images_test.py"
related:
  - /decisions/0070-cluster-maintainer-programs-limit-themselves-with-landlock-and-seccomp.md
verified:
  - by: human:JasperHG90
    at: 2026-12-26T21:37:33Z
---

# ADR 0071: Seccomp alone keeps the cluster maintainer from connecting out


## Context

The cluster maintainer is meant to run on an Orange Pi RV2, a RISC-V board. Its
vendor kernel is Linux 6.6 with Landlock ABI 3. ADR 0070 requires ABI 4, so the
programs refused to start there.

ABI 4 was needed for one thing. A program keeps its open listener after it gives
up new sockets. That listener can be disconnected and then connected to another
machine, and only Landlock ABI 4 refused that.

### Who this affects

The operator, who picks the machine. Anyone who changes the sandbox or the path of
the proxy's socket.

## Decision

The seccomp filter refuses every `connect` to an address of 16 bytes or more, on
every kernel. Seccomp sees the length of an address, though not the address. The
kernel wants at least 16 bytes for IPv4 and 24 for IPv6, so what is left is a Unix
socket with a short path. Landlock keeps the file limits and needs ABI 3.

We tried this on the board, and every attack was refused. A newer kernel was the
other choice, but the vendor ships none and a stock one may not boot. Using
Landlock's rule only where the kernel has it would mean that a laptop tests other
limits than the board has.

- The filter **MUST** refuse a `connect` of 16 bytes or more, and every `bind`.
- `PROXY_SOCKET` **MUST** be at most 12 characters long, and a program **MUST**
  refuse to start on a longer one.
- The kernel **MUST** offer Landlock ABI 3, which is Linux 6.2.
- The attacks **MUST** pass on a new kind of machine before it gets a credential.
  `just test-sandbox-on` runs them there.

## Consequences

### What becomes easier

- The programs run on the RISC-V board, and on any kernel from Linux 6.2.
- One set of limits is tested on the laptop and holds on the board.

### What becomes harder

- The socket's path is short: `/sock/proxy`.
- A program that needs a longer Unix socket path cannot have one.

### Risks we accept

- Seccomp now holds this rule alone. On newer kernels Landlock used to back it up,
  also against a send that connects.
- A future kernel could accept a shorter address for some protocol on a socket the
  program already holds. The attacks try every length, for IPv4 and IPv6.

## Revisit when

- Every machine that runs these programs has Linux 6.7, so that Landlock can back
  up the filter again.
- A program needs to connect to anything but its proxy.

## Supersedes

- The Landlock ABI 4 rule of [ADR 0070](0070-cluster-maintainer-programs-limit-themselves-with-landlock-and-seccomp.md): seccomp refuses outgoing connections on every kernel, so ABI 3 is enough.
