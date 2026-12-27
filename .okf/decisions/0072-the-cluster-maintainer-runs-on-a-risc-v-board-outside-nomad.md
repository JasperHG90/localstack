---
type: decision
title: "ADR 0072: The cluster maintainer runs on a RISC-V board outside Nomad"
description: "The cluster maintainer runs with Docker Compose on a riscv64 board that has no Nomad, Vault or Consul, and a playbook copies its credentials there."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-26T22:55:33Z
status: stable
sources:
  - resource: "bootstrap/playbooks/configure_cluster_maintainer.yml"
  - resource: "bootstrap/inventory/riscv_board.ini"
  - resource: "applications/cluster-maintainer/compose.board.yaml"
related: []
verified:
  - by: human:JasperHG90
    at: 2026-12-26T22:55:46Z
---

# ADR 0072: The cluster maintainer runs on a RISC-V board outside Nomad

## Context

**Who this affects:** whoever deploys the cluster maintainer or adds a machine
that is not a cluster node.

The operator wants the cluster maintainer on an Orange Pi RV2, a riscv64 board
with 2 GB of memory. HashiCorp publishes no Nomad, Vault or Consul for riscv64.
Every other service here is a Nomad job that gets its credentials from Vault
while it runs, and neither works on this board.

The diagnostician gains from the distance: it runs when Nomad, Vault or a
cluster node is down, though it still needs agentgateway for its model and
OpenObserve for its logs.

## Decision

The programs run on the board with Docker Compose, from the compose file a
laptop uses and one file on top.

- The board **MUST NOT** be in `bootstrap/inventory/cluster.ini`. Playbooks that
  target `all` would install HashiCorp packages and Podman there.
- Terraform makes every credential and keeps it in Vault. The playbook copies
  each program's own files to the board. The board **MUST NOT** hold a Vault
  token.
- The sandbox attacks **MUST** pass on the board before a credential is copied
  there.
- The programs' network **MUST NOT** have a way out other than their proxies.
  Docker publishes no port on such a network, so systemd forwards two ports and
  accepts agentgateway's node only.
- Callers reach the agents through agentgateway, never at the board's address.

Rejected:

- **Cross-compile Nomad and Consul.** It needs a fork of `raft-boltdb`, and
  every upgrade after that is ours to build and test.
- **Run the agents on a cluster node.** That needs no new machinery, but the
  operator chose the board, and radxa had under 600 MB free in September.
- **A Vault agent on the board.** Vault has no riscv64 build either.

## Consequences

- The credentials on the board do not expire. Whoever takes the board or gets
  root on it can read logs and metrics and use the models until Terraform
  replaces them. Each is limited to what its program reads, and none can change
  the cluster. An OpenObserve login can also list users and write rows, which no
  grant prevents.
- A changed credential reaches the board only when someone runs the playbook.
- Nothing watches the board. When it is down, agentgateway answers 503.
- The calls from agentgateway to the board are plain HTTP on the LAN. Someone
  who can listen there sees questions, answers and the token between the two.

## Revisit when

- HashiCorp publishes riscv64 builds.
- A second service has to run on the board.
- The maintainer may file for real: its token then becomes the most valuable
  thing on the board.

## Corrections

- 2026-12-27: Prometheus now watches the board and the two agents that have a
  port, so systemd accepts its node beside agentgateway's, and an alert fires
  when the board or an agent is down.
