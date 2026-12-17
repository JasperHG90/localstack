---
type: plan
title: 'Plan: hermes-a2a-agentgateway'
description: Let a named agent off the cluster send Hermes tasks over A2A through agentgateway, signed in with a Vault token and given the tools of a Telegram chat.
slug: hermes-a2a-agentgateway
schema_version: '2.0'
status: draft
epic: lab-mcp
depends_on: []
priority: null
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T08:41:28+00:00'
---

# hermes-a2a-agentgateway

Relayed from: none

## Intent

Another agent that speaks A2A sends Hermes a task and gets the reply. This
replaces the stub `hermes-a2a-bifrost`, written before agentgateway took over
from Bifrost (ADR 0065). Calling Hermes from Claude Code, which has no A2A
client, is left out (operator, 2026-12-17).

Three parts change:

- **Hermes** (`deployments/applications/services/hermes.hcl`,
  `deployments/applications/services/hermes/config.yaml`). Turn on the A2A
  server that `v0.23.4` carries, on port 9900. Give each caller its own token
  in `A2A_PEER_TOKENS` and name it in `A2A_TRUSTED_PEERS`: Hermes tells peers
  apart only by token. Only the gateway holds these tokens. Set
  `A2A_PUBLIC_URL` to the route's address, path included.
- **The tools a caller gets** (`config.yaml`, `platform_toolsets.a2a`). Tasks
  run in Hermes's main profile, with its saved memory, because the operator is
  the only one who uses Hermes (operator, 2026-12-17).
  The `a2a` entry holds the same list as `telegram`, so a caller gets what the
  operator gets in a chat.
- **agentgateway** (`deployments/applications/services/agentgateway/gateway.yaml`,
  `deployments/applications/services.tf`). Add an A2A route that checks the
  caller's Vault token, refuses a `gateway_caller` without a grant, and sends
  Hermes that caller's token. It also refuses `ListTasks`, because Hermes shows
  any caller everyone's tasks. `spike:hermes-a2a-agentgateway/1` has a config
  that does all of this.

Before someone else's agent gets a grant, move callers to a guest profile with
its own memory and tools. `spike:hermes-a2a-agentgateway/2` shows how, and the
trap in it.

Port 9900 opens only to the gateway. The sandbox of ADR 0066 must not reach it.

Outcome: a granted caller fetches Hermes's agent card from agentgateway, with
the gateway's address on it, and gets a reply to a task. A caller without the
grant, or with no token, is refused.

## Problems

- P1: An agent off the cluster has no A2A way to hand Hermes a task and read the reply.
- P2: Hermes lets any A2A caller list every other caller's tasks, and so read and continue them.

## Goals

- G1: A granted agent sends Hermes a task through agentgateway and gets the reply, and nobody else can.
- G2: One A2A caller cannot find another caller's tasks.

## Outcomes

### O1: A task sent to Hermes through agentgateway gets a reply for a granted caller only
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/agentgateway/gateway.yaml`, `deployments/applications/services.tf`
- checked by: an A2A client sending one task with a granted token, one with an ungranted token and one with none
- seen by: operator

### O2: agentgateway refuses a request that lists tasks
- kind: support
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/applications/services/agentgateway/gateway.yaml`
- checked by: two callers, where the second asks for the task list and is refused
- seen by: operator

## Could invalidate this plan

- agentgateway 1.8.1 may not be able to check a token and then send Hermes a
  different one for each caller on one A2A route. Settled: it can
  (`spike:hermes-a2a-agentgateway/1`).
- agentgateway may not speak A2A v1.0, which is what Hermes serves, or may not
  rewrite the address on a v1.0 agent card. Settled: it does both
  (`spike:hermes-a2a-agentgateway/1`).

Accepted by the operator on 2026-12-17: a task sent in the first seconds after
Hermes starts comes back completed and empty, and every caller's task holds
Hermes's saved memory.
