---
type: plan
title: 'Plan: openobserve-moderation-judge'
description: Run the moderation question set from the content moderation prototype on live agentgateway traffic, monitor-only, with the scores in OpenObserve.
slug: openobserve-moderation-judge
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-15T05:47:34+00:00'
---

# openobserve-moderation-judge

## Intent

Score live model traffic with the 13 questions of the prototype
`.okf/prototypes/content-moderation-with-a-decision-model` and block nothing.
Each question is an OpenObserve scorer, and two OpenObserve eval jobs run them on
every chat span: one on the prompt, one on the reply.

The scoring model sees the last message of the prompt only, when a user wrote it,
never the history (operator, 2026-12-20). agentgateway writes that message and the
reply to span fields of their own, because an eval job can only map whole fields.
All scoring runs on `local/d1-2B-MLX-4bit` (operator, 2026-12-20).

It works when a new chat span gets one score per question in OpenObserve
without anyone starting it. After some weeks of scores, decide per question
whether it moves to block in agentgateway.
