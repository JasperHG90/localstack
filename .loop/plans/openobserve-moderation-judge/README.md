---
type: plan
title: 'Plan: openobserve-moderation-judge'
description: Run the moderation question set from the content moderation prototype as a monitor-only OpenObserve judge on live Bifrost traffic.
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

The prototype `.okf/prototypes/content-moderation-with-a-decision-model`
measured 13 predicate questions on `ollama/clef:27b` through Bifrost's
`/v1/decisions`. Its `questions.json` holds each question, the side it applies
to, its threshold and its action. On 214 real texts no block question fired.
Real traffic held no harmful content, so the numbers show the set stays quiet,
not how much it catches.

Run the set as a monitor-only OpenObserve judge on the "Bifrost decisions"
provider, scoring the last user message and the reply of each chat span. Cut
each text to a few thousand tokens: a decisions call over 65,536 tokens fails.
Skip the `openobserve` caller, whose judges quote what they grade. Nothing
blocks. Each score lands where it can be charted and alerted on.

It works when a new chat span gets one score per question in OpenObserve within
the judge's period. After some weeks of scores, decide per question whether it
moves to block in `bifrost-guard-plugin`.
