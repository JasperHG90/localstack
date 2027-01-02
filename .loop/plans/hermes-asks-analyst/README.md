---
type: plan
title: 'Plan: hermes-asks-analyst'
description: The operator asks the trace analyst through Hermes, from their own Telegram messages only.
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T07:48:32+00:00'
slug: hermes-asks-analyst
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# hermes-asks-analyst

Relayed from: none

## Intent

The operator asks the trace analyst a free question from their Telegram chat with
Hermes, and gets its whole answer, as they already can with their own gateway
token. A new Hermes plugin, `new:deployments/applications/services/hermes/ask_analyst.py`,
sends the question to `/a2a/cluster-analyst` through Hermes's token sidecar. It
returns the answer and the `contextId`, and takes a `contextId` back, so that a
follow-up question continues the conversation.

The traces hold every caller's prompts, so `mac_tools_guard` refuses the tool to
every turn that the operator's own Telegram message did not start: scheduled
jobs, webhooks, A2A tasks, other chats and the turns Hermes starts by itself.

ADR 0086 says that the analyst's route admits only `operator`. A new draft record
replaces that requirement.

## Problems

- P1: The operator cannot ask the trace analyst from Telegram, because the gateway admits only `operator` and Hermes has no tool for it.

## Goals

- G1: The operator asks the trace analyst through Hermes as they do with their own token, and nobody else can through Hermes.

## Outcomes

### O1: Hermes has a tool that asks the analyst a free question and continues a conversation
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2, O3
- touches: `new:deployments/applications/services/hermes/ask_analyst.py`, `new:deployments/applications/services/hermes/ask_analyst.yaml`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services.tf`, `deployments/applications/services/hermes/config.yaml`
- checked by: tests that run the plugin against a made-up gateway, and one real question after the deploy
- seen by: operator

### O2: Only a turn that the operator's own Telegram message started may use the tool
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/mac_tools_guard.py`
- checked by: tests of the guard for a typed turn, automatic turns, other platforms and scheduled jobs
- seen by: operator

### O3: The gateway admits Hermes to the analyst with a token of its own
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/variables.tf`
- checked by: the gateway route tests in `cli/tests/test_cluster_maintainer.py`
- seen by: calling code

## Could invalidate this plan

- Hermes might not tell the operator's own message from a turn it started itself. It does: spike:hermes-guard-automatic-turns/2.
- Hermes might not load a plugin's tool in the Telegram chat. It does, on every platform: spike:hermes-asks-diagnostician/2.
