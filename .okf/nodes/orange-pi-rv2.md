---
type: node
title: orange-pi-rv2, the board outside the cluster
description: "The Orange Pi RV2 (192.168.2.48) is a riscv64 board that runs the cluster maintainer with Docker Compose. Nomad, Vault and Consul have no riscv64 build, so it is no cluster node: a playbook of its own sets it up and copies its credentials."
tags: [node, orange-pi-rv2, riscv64, docker, cluster-maintainer]
status: stable
sources:
  - id: inventory
    resource: bootstrap/inventory/riscv_board.ini
  - id: playbook
    resource: bootstrap/playbooks/configure_cluster_maintainer.yml
  - id: compose
    resource: applications/cluster-maintainer/compose.board.yaml
---

# orange-pi-rv2, the board outside the cluster

The board runs one thing: the [cluster
maintainer](../../applications/cluster-maintainer/README.md). [ADR
0072](/decisions/0072-the-cluster-maintainer-runs-on-a-risc-v-board-outside-nomad.md)
says why it runs there, and why without Nomad.

| Fact | Value | Source |
|---|---|---|
| Names | inventory `orange_pi_rv2`, hostname `orangepirv2`, SSH user `orangepi` | `bootstrap/inventory/riscv_board.ini` |
| Address | `192.168.2.48` | same |
| OS and kernel | Ubuntu 24.04, vendor kernel `6.6.63-ky`, Landlock ABI 3 | read on the board, 2026-12-26 |
| CPU, RAM | 8 riscv64 cores (Ky X1), 1958 MB, no swap | same |
| Disks | the system on a 29 GB SD card. A 238 GB NVMe disk with no file system is unused | same |
| Runtime | Docker 29.1 and Compose 2.40, from Ubuntu's packages | same |

## What runs here

| Container | Reached on | Holds |
|---|---|---|
| `orchestrator` | port 8080, from agentgateway's and Prometheus's nodes only | its gateway key, a token for the diagnostician and one for the maintainer, the secret that signs its reports |
| `diagnostician` | port 8081, from agentgateway's and Prometheus's nodes only | its gateway key, an OpenObserve login, a Nomad token that only reads, the secret that signs its reports on alerts |
| `analyst` | port 8082, from agentgateway's and Prometheus's nodes only | its gateway key, an OpenObserve login for traces, scores and its own evals, the secret that signs its daily report, which is off |
| `maintainer` | the orchestrator only | its gateway key, a GitHub token. It is off while Vault holds no such token |
| one proxy per program | a Unix socket | nothing |

`prometheus-node-exporter`, Ubuntu's package, runs beside them as a systemd
service on port 9100, which it opens to Prometheus's node (`192.168.2.47`) only.

The orchestrator, the diagnostician, the maintainer and their proxies peaked at
28 MiB together while they answered six questions
(spike:cluster-maintainer-deploy/1). That was before the analyst.

## How it differs from a cluster node

- **No inventory entry in `cluster.ini`.** Its playbooks install HashiCorp
  packages and Podman on `all`. The board has
  `bootstrap/inventory/riscv_board.ini`.
- **No Vault.** Terraform writes the credentials to Vault under
  `default/cluster-maintainer/`, and the playbook copies them to
  `/etc/cluster-maintainer/<program>/`. They do not expire. After a change to
  one, run the playbook again.
- **No Consul.** agentgateway holds the board's address as text
  (`cluster_maintainer_routes` in `deployments/applications/services.tf`).
- **No published ports.** The programs are on a Docker network without a way
  out, for which Docker publishes nothing. systemd listens on 8080, 8081 and
  8082, refuses every address but `192.168.2.50` (agentgateway) and
  `192.168.2.47` (Prometheus), and forwards to the container.
- **Metrics as on a cluster node, set up by the playbook.** Prometheus scrapes
  the board in its job `node`, so `NodeDown` and the other alerts on nodes cover
  it. Its job `cluster_maintainer` reads `/metrics` on the three agents with a
  port, which asks for no token and holds counts only, and
  `ClusterMaintainerDown` fires when one is down.
- **No log shipping.** The programs' logs stay in Docker on the board. A release
  note can steer the maintainer's words, and the diagnostician would read them in
  OpenObserve. What the maintainer did reaches the operator as a report through
  Hermes instead
  ([ADR 0075](/decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md)).

## When something is wrong

- `docker compose -p cluster-maintainer ps` and `logs` on the board show the
  programs. `systemctl status cluster-maintainer-orchestrator.socket` shows the
  way in.
- agentgateway answers 503 when the board or the program is down.
- A program that stops at once names the limit its kernel cannot apply, or the
  file it cannot read.
