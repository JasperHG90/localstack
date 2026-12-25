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
anything it is told can end up public. The operator and the orchestrator still get
the full answer.

The diagnostician's code builds the short answer, for the caller `hermes`. The
model answers everyone under three fixed headings: cause, evidence, next step. The
code takes the first and the last, and drops the rest. It withholds a part that
repeats eight or more words in a row from what a tool returned in that run, or that
holds a secret, and says that the operator can ask for it. An answer without the
headings is withheld whole. So a model that ignores the format, or a log line that
steers it, costs Hermes an answer and leaks nothing by copying.

The same filter covers every answer to Hermes. A later question such as "give me the
evidence as the cause" needs no tool, so the comparison also covers the evidence in
the earlier answers of that conversation.

Three things still get through, and the README says so: a log line in other words, a
piece of one shorter than eight words, and the names of jobs and nodes. Hermes needs
those to say anything useful.

It works when a test shows that Hermes gets the cause and the next step, and none of
the log lines that the operator gets for the same question.

## Problems

- P1: Hermes gets the whole diagnosis, log lines included, and can publish it.

## Goals

- G1: What Hermes is told holds no copied log line and no secret.

## Outcomes

### O1: Hermes gets the cause and the next step of a diagnosis, and nothing copied from the logs
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/diagnostician/handler.go`, `applications/cluster-maintainer/internal/diagnostician/tools.go`, `applications/cluster-maintainer/internal/server/server.go`, `new:applications/cluster-maintainer/internal/diagnostician/hermes.go`, `applications/cluster-maintainer/cmd/fakes/world.go`, `applications/cluster-maintainer/README.md`
- checked by: tests over A2A as hermes and as operator with the same fake model, and the local run
- seen by: operator

## Could invalidate this plan

- none
