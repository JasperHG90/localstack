---
type: plan
title: 'Plan: hermes-asks-diagnostician'
description: Hermes can ask the cluster's diagnostician what is wrong, over A2A, from the operator's Telegram chat.
tags:
- plan
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T05:55:19+00:00'
slug: hermes-asks-diagnostician
epic: cluster-maintainer
depends_on: []
priority: null
schema_version: '2.0'
---

# hermes-asks-diagnostician

Relayed from: none

## Intent

The operator asked Hermes on Telegram to reach the cluster maintainer, and it could
not. ADR 0069 lets Hermes ask for a diagnosis and agentgateway accepts its calls, but
Hermes was never given a way to make one: its Telegram chat has no A2A tool, it knows no
agent, and its shell runs in a sandbox that cannot reach the gateway.

Hermes 0.23.4 ships an A2A client, the toolset `a2a`. It runs in Hermes's own process.
Telegram gets that toolset, and Hermes's config names one agent, the diagnostician, at
the address of Hermes's token sidecar, which adds Hermes's Vault token.

The client reads the agent's card first and then calls the address on the card. That is
the gateway's public name, so the call would go past the sidecar without a token. The
sidecar therefore handles `/a2a/` as A2A traffic, and rewrites the card's address to its
own. Only Hermes's sidecar gets this route, so the other jobs do not restart.

The orchestrator and the maintainer still refuse Hermes. Tasks that other agents send to
Hermes do not get the toolset, so an agent cannot use Hermes to reach another one.

It works when the operator asks Hermes on Telegram whether anything is wrong with the
cluster and the answer comes from the diagnostician.

## Problems

- P1: Hermes has no tool and no known agent to ask for a diagnosis.
- P2: Hermes's A2A client leaves the token sidecar after it read the agent's card, so the gateway refuses its call.

## Goals

- G1: The operator can ask Hermes about the cluster and get the diagnostician's answer.

## Outcomes

### O1: Hermes's Telegram chat can call the diagnostician by name
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services.tf`, `docs/reference/llm-gateway.md`, `.okf/components/hermes.md`
- checked by: a test of the rendered config, and a question on Telegram after the deploy
- seen by: operator

### O2: The call stays on Hermes's token sidecar and carries its token
- kind: support
- goal: G1
- fixes: P2
- needs: none
- touches: `deployments/applications/services/agentgateway/token_proxy.yaml`, `deployments/applications/services.tf`, `.okf/components/agentgateway.md`, `new:cli/tests/test_hermes_a2a_client.py`
- checked by: a test that sends a card and a call through the real sidecar
- seen by: calling code

## Could invalidate this plan

- The sidecar cannot keep Hermes's client on its own address. Settled by spike:hermes-asks-diagnostician/1.
