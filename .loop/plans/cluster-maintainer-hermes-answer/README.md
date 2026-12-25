---
type: plan
title: 'Plan: cluster-maintainer-hermes-answer'
description: Give Hermes only the cause and the next step of a diagnosis, never a log line.
slug: cluster-maintainer-hermes-answer
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-split
- cluster-maintainer-local-run
- cluster-maintainer-orchestrator
tags:
- plan
generated:
  by: process:loopctl/3.2.0
  at: '2026-12-25T22:02:16+00:00'
---

# cluster-maintainer-hermes-answer

## Intent

Hermes gets only the cause and the next step of a diagnosis, never raw log lines
or the evidence (operator, 2026-12-25). Hermes holds a GitHub token of its own, so
anything it is told can end up public. The callers `operator` and `orchestrator` get
the full answer, and every other name gets the short one, so a misspelled name fails
to the safe side.

The diagnostician's code builds the short answer. The model answers everyone under
three fixed headings: cause, evidence, next step. The code takes the first and the
last, and drops the rest. It withholds a part, and says that the operator can ask
for it, when the part

- repeats five or more words in a row from what a tool returned in that run,
- holds a whole log line or a whole Nomad event message of three words or more, or
- holds a secret.

An answer without the headings is withheld whole. So a model that ignores the
format, or a log line that steers it, costs Hermes an answer and leaks nothing by
copying.

The conversation kept for such a caller holds only what it was sent. A later
"repeat the cause" then has nothing withheld to repeat.

`recall` returns the diagnostician's own old conclusions, which the model should
repeat when they are confirmed. So of a remembered fact only its evidence counts as
log text. To keep that safe, `remember` refuses a conclusion or a fix that breaks the
rules above, and asks for it in other words.

Some things still get through, and the README says so: a log line in other words, a
piece of one shorter than five words, a whole line of one or two words, and the names
of jobs and nodes. The operator accepted that Hermes gets a cause, and a cause is a
log line in other words.

It works when a test shows that Hermes gets the cause and the next step, and none of
the log lines that the operator gets for the same question, also when it asks again.

## Problems

- P1: Hermes gets the whole diagnosis, log lines included, and can publish it.

## Goals

- G1: What Hermes is told holds no evidence, no copied log line of three words or more, and no secret.

## Outcomes

### O1: Hermes gets the cause and the next step of a diagnosis, without the evidence and without copied log lines
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/diagnostician/handler.go`, `applications/cluster-maintainer/internal/diagnostician/tools.go`, `applications/cluster-maintainer/internal/diagnostician/memory.go`, `applications/cluster-maintainer/internal/server/server.go`, `new:applications/cluster-maintainer/internal/diagnostician/hermes.go`, `applications/cluster-maintainer/cmd/fakes/world.go`, `applications/cluster-maintainer/README.md`
- checked by: tests over A2A as hermes and as operator with the same fake model: a short log line, a second question, a remembered problem; and the local run
- seen by: operator

## Could invalidate this plan

- none
