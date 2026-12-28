---
type: plan
title: 'Plan: message-the-maintainer'
description: "The operator can ask Hermes on Telegram for the cluster maintainer's last report, or have it check for updates now. Any agent with a gateway token gets the last report over A2A."
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-28T09:46:48+00:00'
slug: message-the-maintainer
epic: null
depends_on: [maintainer-reports-to-hermes]
priority: null
schema_version: '2.0'
---

# message-the-maintainer

Relayed from: none

## Intent

The operator asked on 2026-12-28 to message the maintainer from outside the lab, and to
get an answer from its last report or from a live check. Today only a request with a
Vault token from the LAN or the tailnet reaches the orchestrator, which no phone sends.
Hermes is on the operator's Telegram, but the orchestrator refuses it.

The operator also wants any outside agent to be able to ask the maintainer over A2A what
is up. So `/a2a/cluster-maintainer` lets in every caller that agentgateway knows, still with
a Vault token. Whatever such an agent writes, it gets the last report and whether work is
running. No model reads its message, so the message can steer nothing. The callers without
an entry of their own share one name at the orchestrator, `agent`, which may start nothing.
The agent's card says what a caller gets.

Hermes gets a second tool, `ask_maintainer`. It asks for the report like any agent, and may
also send two fixed requests: `check` starts a check of everything, and `update` with a
component's name starts that one. A check takes minutes. The tool returns at once, and the
result follows as the usual report on Telegram.

The orchestrator uses nothing else that Hermes writes. Hermes can read private logs through
the diagnostician, and what the maintainer files is public, so no free text may pass from
one to the other. The words are fixed at the orchestrator, where Hermes cannot change them.
Only the operator's token still reaches the orchestrator's model. This is the rule of ADR 0069 for the maintainer, applied
to one more caller. The maintainer itself still refuses Hermes. What a misled Hermes can do
is start a check, and the maintainer does one at a time.

The answer holds only what the report may hold (ADR 0075): text that code wrote.

The operator's own requests need the same care. On 2026-12-28 the operator's token asked
for a check, and the orchestrator's model answered that it had started without calling the
tool. Nothing ran. So `check` and `update` with a component's name skip the model for the
operator too, and every answer of the model ends with a line that code writes: what the
maintainer is doing now, or when its last work ended.

It works when the operator writes to Hermes on Telegram "ask the maintainer what it
found" or "let the maintainer check now" and gets the report, and when another agent with a
token asks "what is up?" at `/a2a/cluster-maintainer` and gets the last report.

## Problems

- P1: From Telegram the operator can neither ask the maintainer for its result nor start a check.
- P2: An agent other than the operator's gets a refusal at `/a2a/cluster-maintainer`.
- P3: The orchestrator's model can say that work has started when nothing has, and the operator cannot tell.

## Goals

- G1: The operator can reach the maintainer from a phone, wherever they are.
- G2: Any agent with a token for the gateway can ask the maintainer what is up.
- G3: The operator can trust what the orchestrator says about running work.

## Outcomes

### O1: Every caller the gateway knows gets the last report over A2A, and only Hermes and the operator can start work
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `applications/cluster-maintainer/internal/orchestrator/orchestrator.go`, `applications/cluster-maintainer/internal/orchestrator/handler.go`, `applications/cluster-maintainer/internal/orchestrator/report.go`, `applications/cluster-maintainer/internal/orchestrator/orchestrator_test.go`, `applications/cluster-maintainer/internal/orchestrator/report_test.go`, `applications/cluster-maintainer/internal/server/server.go`, `applications/cluster-maintainer/README.md`, `deployments/applications/services/agentgateway/gateway.yaml`, `deployments/applications/services.tf`, `deployments/applications/variables.tf`, `cli/tests/test_cluster_maintainer.py`, `docs/reference/llm-gateway.md`
- checked by: tests that send the requests, and other texts, as Hermes and as another agent
- seen by: calling code

### O2: Hermes has a tool that sends those requests
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:deployments/applications/services/hermes/ask_maintainer.py`, `new:deployments/applications/services/hermes/ask_maintainer.yaml`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services.tf`, `new:cli/tests/test_hermes_asks_maintainer.py`, `.okf/components/hermes.md`, `docs/reference/llm-gateway.md`, `docs/how-to/ask-the-cluster-maintainer.md`
- checked by: tests of the tool against a made-up gateway, and a message on Telegram after the deploy
- seen by: operator

### O3: The operator's fixed requests skip the model, and code states the maintainer's work under every answer of the model
- kind: behaviour
- goal: G3
- fixes: P3
- needs: O1
- touches: `applications/cluster-maintainer/internal/orchestrator/orchestrator.go`, `applications/cluster-maintainer/internal/orchestrator/handler.go`, `applications/cluster-maintainer/internal/orchestrator/orchestrator_test.go`, `applications/cluster-maintainer/README.md`, `docs/how-to/ask-the-cluster-maintainer.md`
- checked by: a test in which a made-up model claims a start and calls no tool
- seen by: operator

## Could invalidate this plan

- agentgateway cannot show one shared backend token for every caller without an entry of its own. Settled by spike:message-the-maintainer/1.
