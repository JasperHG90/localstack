---
type: decision
title: "ADR 0078: Hermes's MacBook is one Nomad node that runs native jobs and gVisor containers"
description: "The MacBook is one Nomad node: native jobs run as the user and reach the Apple apps, and containers run under gVisor in a VM."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-30T13:11:01Z
status: stable
sources:
  - resource: "bootstrap/roles/macos_node"
  - resource: "bootstrap/playbooks/configure_macbook.yml"
  - resource: "bootstrap/inventory/macbook.ini"
related:
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0072-the-cluster-maintainer-runs-on-a-risc-v-board-outside-nomad.md
verified:
  - by: human:JasperHG90
    at: 2026-12-30T15:09:04Z
---

# ADR 0078: Hermes's MacBook is one Nomad node that runs native jobs and gVisor containers

## Context

The operator wants Hermes to read their calendar, reminders, mail, notes and messages. Only a
Mac has those apps. macOS grants access to them per program, and only in a login session. A
container or a system daemon cannot get it. Hermes also needs a sandbox for the commands its
model writes ([ADR 0066](/decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md)),
and gVisor needs Linux.

### Who this affects

The operator, who owns the Mac and its data. Anyone who may submit a Nomad job.

## Decision

The MacBook is one Nomad node. Nomad runs as the logged-in user and starts native jobs with
`raw_exec`, and containers with the `docker` driver under gVisor, in a Linux VM.

A job on the Mac thus keeps its short-lived Vault credentials.

Rejected:

- **Outside Nomad, like the RISC-V board.** Its credentials would not expire.
- **The VM as a second node.** One machine would be two nodes to look after.
- **Nomad's job folders shared with the VM.** Containers would get their files the usual way, but
  the folders also hold the tokens of the native jobs.

Requirements:

- The Mac **MUST** be in the node pool `macbook`, and a job **MUST** name that pool to run there.
- The VM **MUST NOT** mount a folder of the Mac.
- A container **MUST** run under gVisor.
- A container **MUST** reach only the internet and port 1934 on the Mac, and Docker **MUST NOT**
  start without the rules that enforce it.
- A container port **MUST** use the host network `loopback`.
- A program that reads Calendar or Reminders **MUST** be its own responsible process. macOS
  refuses one that it counts as part of Nomad.

## Consequences

### What becomes easier

- Hermes can use the Apple apps and stay a Nomad job.
- An escape from gVisor finds no token of Hermes in the VM.

### What becomes harder

- A container's `/local`, `/secrets` and `/alloc` are empty. Its inputs come as environment variables,
  its data in a Docker volume.
- The Mac has no Consul agent, so its jobs are not in Consul.
- A person has to allow each Apple app once, at the Mac's screen.

### Risks we accept

- `raw_exec` isolates nothing. A job there reads what the user reads, mail included. The pool
  stops accidents only: whoever may submit a job may name the pool.
- FileVault is off, so that the Mac logs in by itself after a reboot. Whoever takes the Mac can
  read its disk.
- Root in the VM, after an escape from gVisor, can remove the network rules. It then reaches the
  LAN and the Mac's loopback ports, but still not the tokens in Nomad's job folders.

## Revisit when

- Someone other than the operator may submit jobs. The pool then needs an access rule.
- macOS stops running on this Mac. Version 26 is the last one for Intel.

## Corrections

- 2026-12-30: a container also reaches port 1936 on the Mac, Hermes's git push proxy
  ([ADR 0080](/decisions/0080-the-sandbox-pushes-to-github-through-a-proxy-that-holds-the-token.md)).
- 2027-01-02: the container of Hermes's chats also reaches port 3672 on the Mac, forage's
  ([ADR 0095](/decisions/0095-scripts-in-hermes-s-sandbox-read-web-pages-through-forage.md)).
