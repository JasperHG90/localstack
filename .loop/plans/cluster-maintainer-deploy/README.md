---
type: plan
title: 'Plan: cluster-maintainer-deploy'
description: Run the cluster maintainer on the RISC-V board with Docker Compose, outside Nomad, with its own credentials and host list per program.
slug: cluster-maintainer-deploy
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-hermes-answer
- cluster-maintainer-orchestrator
- cluster-maintainer-write-limits
- cluster-maintainer-local-run
- cluster-maintainer-older-kernel
status: draft
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:05:03+00:00'
---

# cluster-maintainer-deploy

## Intent

The agents run on the operator's Orange Pi RV2, a riscv64 board at 192.168.2.48
(operator, 2026-12-26). Nomad, Vault and Consul have no riscv64 build, so none of
them goes on the board, not even a client. Docker Compose runs the programs from
the same compose file a laptop uses, and Docker restarts them after a reboot.

The board is reached over SSH by a playbook of its own with an inventory of its
own. The cluster's inventory stays without it, because playbooks that target
`all` would install HashiCorp packages and Podman there. The images are built on
the operator's machine and copied over SSH, so the board needs no registry login.

The board never talks to Vault. Terraform makes the credentials and keeps them in
Vault, and the playbook copies each program its own files:

- an agentgateway virtual key per program, for `ollama/deepseek-v4.1-flash:1214`
  (operator, 2026-12-26), and for the diagnostician the embedding model too;
- an OpenObserve service account for the diagnostician that reads metrics and the
  `nomad` and `journal` log streams, and no traces or other streams. Like every
  OpenObserve login it can also list users and write rows;
- a Nomad token for the diagnostician that can read jobs, allocations and nodes
  over HTTPS. Terraform makes it and it does not expire, because nothing on the
  board could renew one from Vault;
- a token per caller of each agent, without which a program does not start;
- a GitHub token for the maintainer, which only the operator can make. Without it
  the maintainer and its proxy are not started, the orchestrator runs without
  them, and the playbook says so.

agentgateway serves the agents over A2A, as it serves Hermes (operator,
2026-12-26). `/a2a/cluster-maintainer` is the orchestrator, for `operator`.
`/a2a/cluster-diagnostician` is the diagnostician, for `operator` and `hermes`,
because Hermes may ask for a diagnosis only and gets the cause and the next step.
Teaching Hermes to use its route is not part of this ticket.
The gateway checks the caller's Vault token and shows the agent another token per
caller and per agent, so an agent still knows who asks.

The board opens one port per route, and only agentgateway's node may connect. The
containers keep their internal network without a way out, so a forwarder on the
board, systemd's own, listens on the port and passes to the container.

The maintainer keeps DRY_RUN set. The programs' logs stay on the board and do not go to OpenObserve,
because a release note can steer the maintainer's words and the diagnostician
would read them.

It works when a real model answers a real question about the cluster from the
deployed diagnostician, asked through agentgateway, and does so again after the
board restarts.

## Problems

- P1: The cluster maintainer runs nowhere but on a laptop with fakes, and the machine it is meant for cannot run Nomad.

## Goals

- G1: The operator can ask the cluster maintainer about the real cluster at any time, with each program holding only its own credentials.

## Outcomes

### O1: One command puts the programs on the board, where they start again by themselves after a restart
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `new:bootstrap/playbooks/configure_cluster_maintainer.yml`, `new:bootstrap/inventory/riscv_board.ini`, `new:applications/cluster-maintainer/compose.board.yaml`
- checked by: a test of the merged compose file, and a question answered on the board after a restart
- seen by: operator

### O2: Each program has its own credential for each service it reads, limited to what it needs
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/variables.tf`, `deployments/applications/secrets.tf`, `deployments/infrastructure/machine_roles.tf`
- checked by: calls with each credential that must work, and calls that must be refused
- seen by: operator

### O3: agentgateway serves the orchestrator and the diagnostician over A2A, each to its own list of callers
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/applications/services/agentgateway/gateway.yaml`, `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `docs/reference/llm-gateway.md`
- checked by: a test of the two routes' rules, and a question asked through the gateway as `operator` and as `hermes`
- seen by: operator

## Could invalidate this plan

- The programs with their proxies do not fit in the board's 2 GB of memory. Settled by spike:cluster-maintainer-deploy/1.
- A systemd forwarder on the board cannot reach a container on an internal Docker network, or cannot limit who connects. Settled by spike:cluster-maintainer-deploy/2.
- No set of OpenObserve grants gives the diagnostician metrics and its two log streams without the traces. Settled by spike:cluster-maintainer-deploy/3.
