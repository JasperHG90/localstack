---
type: plan
title: 'Plan: cluster-maintainer-orchestrator'
description: Add an orchestrator agent that is the single entry point for the diagnostician and the repository maintainer.
slug: cluster-maintainer-orchestrator
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-split
- cluster-maintainer-local-run
status: draft
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:04:51+00:00'
---

# cluster-maintainer-orchestrator

## Intent

An orchestrator agent, in its own process, that both agents report to
(operator, 2026-12-25). It is the entry point for the operator, and it runs
the schedule for update checks. Hermes may call it for a diagnosis only, and
the system works when Hermes is down.

It holds no GitHub token and no OpenObserve login. It passes the maintainer
fixed fields only (task type, component, version), never free text, so log
lines cannot reach a public issue. The maintainer returns a status and GitHub
links, never release note text, which is untrusted.

Hermes gets only the cause and the next step of a diagnosis, never raw log
lines or the evidence (operator, 2026-12-25). Hermes holds a GitHub token of its
own, so anything it is told can end up public. The operator still gets the full
answer. The diagnostician builds the short answer itself, so that the rule holds
for a call that skips the orchestrator.

It works when a question gets a diagnosis, when an update check starts on
schedule, when a test shows free text cannot reach the maintainer, and when a
test shows Hermes gets no log line that the operator does get.
