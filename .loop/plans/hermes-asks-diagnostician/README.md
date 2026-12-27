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
Hermes was never given a way to make one: it has no tool for it, and its shell runs in a
sandbox that cannot reach the gateway.

Hermes gets one tool, `ask_diagnostician`, which takes a question and nothing else. It is
a small plugin that Hermes loads from its config folder. It sends the question to one
fixed address, Hermes's token sidecar, which adds Hermes's Vault token and passes the call
to the gateway.

Hermes ships an A2A client, the toolset `a2a`, and this change turns it off everywhere, in
`agent.disabled_toolsets`. Today no platform lists it, but a cron job names its own
toolsets and could still get it. Its tools call any
address the model names, from the process that holds Hermes's tokens, which ADR 0066 put
out of the model's reach. It also leaves the sidecar after it read an agent's card, so the
gateway refuses it (spike:hermes-asks-diagnostician/1).

Hermes turns a plugin's tools on for every platform, so cron jobs, email and tasks from
other agents can ask too. This plan takes that as it is, and the pull request tells the
operator: Hermes gets only the cause and the next step,
and the tool can do nothing else.

Hermes stops a tool after 420 seconds by default. The limit becomes 600, above the 570
that the gateway waits.

It works when the operator asks Hermes on Telegram whether anything is wrong with the
cluster and the answer comes from the diagnostician.

## Problems

- P1: Hermes has no tool that can ask for a diagnosis, and the client it ships is too open to use.

## Goals

- G1: The operator can ask Hermes about the cluster and get the diagnostician's answer.

## Outcomes

### O1: Hermes can ask the diagnostician a question, and cannot use the tool to call anything else
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/services/hermes/ask_diagnostician.py`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services.tf`, `docs/reference/llm-gateway.md`, `.okf/components/hermes.md`, `new:cli/tests/test_hermes_asks_diagnostician.py`
- checked by: tests of the tool against a made-up gateway, and a question on Telegram after the deploy
- seen by: operator

## Could invalidate this plan

- Hermes does not load a plugin's tool from its config folder, or does not offer it to the model. Settled by spike:hermes-asks-diagnostician/2.
