---
type: plan
title: 'Plan: diagnostician-always-answers'
description: "The maintainer agents keep the answer when the model adds a tool call to its last turn."
tags:
- plan
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T09:16:36+00:00'
slug: diagnostician-always-answers
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# diagnostician-always-answers

Relayed from: none

## Intent

Hermes's first live question to the diagnostician failed on 2026-12-27 with `exceeds max
iterations`, and an earlier question of the operator's that morning did too. The agent
already tells the model on its last turn to answer, and offers it no tools. In the trace
of Hermes's question the model did answer, in full, but put a tool call beside the answer.
Such a call makes the run go on, there is no turn left, and the answer is lost.

When a request offers no tools, a tool call in the reply is dropped and the text is the
answer. A reply that holds only a call has no text to keep, so the model is asked once
more. All three agents share this code and get the fix.

It works when a last turn with a stray tool call still gives the caller the answer.

## Problems

- P1: An answer that comes with a tool call on the last turn is thrown away, and the caller gets an error.

## Goals

- G1: A question to one of the maintainer agents ends in the answer that the model gave.

## Outcomes

### O1: A tool call on the last turn no longer costs the caller the answer
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/agent/agent.go`, `applications/cluster-maintainer/internal/agent/agent_test.go`
- checked by: a test with a fake model that calls a tool on its last turn, beside its answer and instead of it
- seen by: operator

## Could invalidate this plan

- none
