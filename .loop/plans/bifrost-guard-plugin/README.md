---
type: plan
title: 'Plan: bifrost-guard-plugin'
description: Write a Bifrost Go plugin that checks prompts and replies with patterns and the decision model, and blocks or redacts what the policy says.
slug: bifrost-guard-plugin
depends_on:
- openobserve-moderation-judge
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-15T05:47:37+00:00'
---

# bifrost-guard-plugin

## Intent

Bifrost's guardrails, Custom Regex and redaction are Enterprise only. The
open-source v2.7.0 the lab runs loads custom Go plugins, which can stop a call
by returning `LLMPluginShortCircuit{Error: ...}` from `PreLLMHook`. A plain
error from a pre-hook only logs and lets the call through.

The plugin runs patterns with checksums first (card numbers with Luhn, IBAN
with mod-97, BSN with the 11-proef, key and token formats), then one
`/v1/decisions` call with the questions from
`.okf/prototypes/content-moderation-with-a-decision-model/questions.json` that
have reached block after `openobserve-moderation-judge`. Each finding
detects, blocks or redacts. Replies need `PostLLMHook` and the stream chunk
hook.

Two costs to settle before planning. A Go plugin needs a dynamically linked
Bifrost binary built with the same Go version, core version, libc and
architecture, and the official image is static, so the lab would build and
pin its own image. And each checked call waits for the decision model: p50
0.56 s and p95 1.02 s in the prototype.

It works when a call carrying an invented card number is redacted or refused,
and a benign call passes with the added latency measured.
