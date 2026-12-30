---
type: plan
title: 'Plan: macbook-node'
description: "The Intel MacBook joins Nomad as one node that runs native macOS processes and gVisor containers."
slug: macbook-node
schema_version: '2.0'
epic: hermes-macbook
depends_on: []
priority: null
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T12:29:21+00:00'
---

# macbook-node

Relayed from: none

## Intent

The operator wants Hermes and its runtime on a dedicated, always-on Intel MacBook Pro, so that
Hermes can use Calendar, Reminders, Mail, Notes and Messages there. This ticket adds the machine.
`hermes-on-macbook` moves the jobs and `hermes-apple-tools` adds the tools.

The Mac is one Nomad node that can run two kinds of job:

- **A native process, for Hermes.** Nomad runs as a LaunchAgent of the logged-in user and starts it
  with `raw_exec`. macOS grants access to the Apple apps per program and only in a login session, so
  a container or a system daemon cannot have it. The job still gets short-lived credentials from
  Vault through its Nomad identity.
- **A container under gVisor, for the runtime.** Nomad's `docker` driver starts it with the runtime
  `runsc`. Containers on macOS run in a small Linux VM that the container engine manages. That VM is
  no Nomad node. gVisor and the egress rules of `bootstrap/roles/gvisor_runtime` go inside it. The
  VM mounts nothing of the Mac. Nomad's job folders hold the tokens of the native jobs, so sharing
  them would put Hermes's tokens one gVisor bug away from the model's commands. The price is that a
  container's `/local`, `/secrets` and `/alloc` are empty: a job there gets its inputs as
  environment variables (spike:macbook-node/3). This keeps the split of ADR 0066
  (`.okf/decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md`).

`raw_exec` isolates nothing: a `raw_exec` job on the Mac reads what the user reads, mail included. So
the Mac is in a Nomad node pool of its own, and no job lands there without naming the pool.
That stops accidents only: whoever may submit a job may name the pool. The decision record says so.

The Mac gets an inventory file, a playbook and a role of its own, because the playbooks for `all`
install apt packages and Podman. The role pins and checks Nomad and Lima, which runs the VM, and
installs both from their release archives. The Mac has no Consul agent: Nomad gets the server's
address, and no job there registers in Consul.

A draft of the role set the Mac up on 2026-12-30, and it is a node of the cluster now
(spike:macbook-node/1). The helper that reads the calendar in O1's check is that spike's `main.swift`. This ticket brings the role into the repository.

Two facts from that spike shape the later tickets. A program that Nomad starts gets no Calendar
access, not even a prompt, unless it is its own responsible process. And a container reaches the
Mac only on port 1934, where Hermes's OpenViking proxy will listen (spike:macbook-node/4).

`localstack status` and `localstack monitor` call every `system` job degraded since the Mac joined,
because they expect one on each node and do not look at the node pool. They must count only the
nodes of the job's pool.

The Mac does not sleep, also with the lid closed, and the node and its VM return after a reboot. That needs
automatic login, which macOS allows only with FileVault off. The operator chose that on 2026-12-30:
whoever takes the Mac can read its disk, Apple data included.

It works when one test job on the Mac reads a calendar event and a secret from Vault, another runs
under gVisor, and both run again after a reboot.

A decision record ships with this ticket: why Hermes runs there as a native process, and who can start a job on it.

## Problems

- P1: No cluster node can reach the Apple apps, because every node runs Linux.
- P2: gVisor does not run on macOS itself, so the Mac needs a container engine that can use it.
- P3: The CLI reports healthy `system` jobs as degraded once a node is in another pool.

## Goals

- G1: The MacBook can run Hermes next to the Apple apps, and Hermes's runtime apart from them.
- G2: `localstack status` tells the truth about a cluster with more than one node pool.

## Outcomes

### O1: A Nomad job on the Mac reads a calendar event and a Vault secret
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:.okf/decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md`, `new:bootstrap/inventory/macbook.ini`, `new:bootstrap/playbooks/configure_macbook.yml`, `new:bootstrap/roles/macos_node/tasks/main.yml`, `new:bootstrap/roles/macos_node/templates/nomad.hcl.j2`, `bootstrap/justfile`, `bootstrap/README.md`, `new:.okf/nodes/macbook.md`, `.okf/nodes/placement.md`
- checked by: a test job in the Mac's node pool, run again after a reboot
- seen by: operator

### O2: A Nomad container job on the Mac runs under gVisor
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `new:bootstrap/roles/macos_node/templates/sandbox.yaml.j2`, `new:.okf/nodes/macbook.md`
- checked by: a test job that reports gVisor's kernel, and a refused connection from it to the LAN
- seen by: operator

### O3: The CLI judges a `system` job by the nodes of its own pool
- kind: behaviour
- goal: G2
- fixes: P3
- needs: none
- touches: `cli/src/localstack_cli/api/health.py`, `cli/src/localstack_cli/api/nomad.py`
- checked by: a test with nodes in two pools
- seen by: operator

## Could invalidate this plan

- R1: macOS does not grant Calendar, Reminders, Mail or Notes to a program that Nomad starts with `raw_exec` from a LaunchAgent, or forgets the grant after a restart. Settled by spike:macbook-node/1. Full Disk Access, for Messages, is a risk of `hermes-apple-tools`.
- R2: A Nomad client that runs as an ordinary macOS user cannot join this cluster, render Vault templates or give a job its identity token. Settled by spike:macbook-node/1.
- R3: Nomad's `docker` driver on this Mac cannot start a container under `runsc`, or the egress rules inside the VM do not hold, or the VM does not start without a person. Settled by spike:macbook-node/2, spike:macbook-node/4 and spike:macbook-node/1.
- R4: Root in the VM, after an escape from gVisor, reads the tokens of a native job on the same node. Settled by spike:macbook-node/3.
