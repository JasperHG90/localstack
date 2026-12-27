---
type: plan
title: 'Plan: cluster-maintainer-sessions'
description: The cluster maintainer's conversations show in OpenObserve as sessions, with the text of every turn.
tags:
- plan
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T05:09:27+00:00'
slug: cluster-maintainer-sessions
epic: cluster-maintainer
depends_on: []
priority: null
schema_version: '2.0'
---

# cluster-maintainer-sessions

Relayed from: none

## Intent

The operator does not see the cluster maintainer's agents in OpenObserve's sessions,
although their model calls go through agentgateway. The gateway reads the session from
the header `x-session-id`, which the agents do not send: on 2026-12-27 none of their 169
calls in twelve hours had one, against 152 of Hermes's 169.

Each agent will send the conversation as the session: its own name, the caller and the
context ID of the A2A message. Only agentgateway gets the header, so GitHub, OpenObserve
and Nomad do not.

A session alone would show mostly empty turns. After a turn in which the model only
called tools, the agents' library leaves `content` out of the message, as the API
allows. The gateway's rule for `gen_ai.input.messages` then fails, and the call arrives
without its question and answer. The rule will accept a message without `content`.

It works when a question to the orchestrator shows as a session per agent in OpenObserve
with text on every model call.

## Problems

- P1: The agents' calls belong to no session, so OpenObserve does not list their conversations.
- P2: A call whose history has a message without content reaches OpenObserve without its text.

## Goals

- G1: The operator can read in OpenObserve what the agents were asked, did and answered.

## Outcomes

### O1: Every model call of a conversation carries the same session, and no other service gets it
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/api/api.go`, `applications/cluster-maintainer/internal/server/server.go`, `applications/cluster-maintainer/internal/orchestrator/handler.go`, `applications/cluster-maintainer/internal/diagnostician/handler.go`, `applications/cluster-maintainer/internal/maintainer/handler.go`, `.okf/components/openobserve.md`
- checked by: a Go test of the headers the model and the other services get
- seen by: operator

### O2: The gateway records the text of a history with a message that has no content
- kind: support
- goal: G1
- fixes: P2
- needs: none
- touches: `deployments/applications/services/agentgateway/gateway.yaml`, `new:cli/tests/test_agentgateway_spans.py`
- checked by: a test that runs the rule in the real gateway
- seen by: operator

## Could invalidate this plan

- The empty calls have another cause than a message without content, or the gateway cannot test for the field. Settled by spike:cluster-maintainer-sessions/1.
