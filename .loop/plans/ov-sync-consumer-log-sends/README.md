---
type: plan
title: 'Plan: ov-sync-consumer-log-sends'
description: Every OpenViking write, upload and delete by the ov-sync consumer logs one INFO line.
tags:
- plan
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T13:21:03+00:00'
slug: ov-sync-consumer-log-sends
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# ov-sync-consumer-log-sends

Relayed from: none

## Intent

Every change the ov-sync consumer makes in OpenViking writes one INFO log
line: a file written, a file uploaded, a path deleted. On 2026-12-02 the
first pass after v0.2.1 sent about 1,900 OpenViking calls' worth of files
while the consumer logged only five lines, because a successful send or
delete logs nothing. The three client methods every change goes through,
`Write`, `Upload` and `Delete` in
`applications/ov-sync-consumer/internal/consumer/openviking.go`, log on
success, so the log counts the changes OpenViking receives. It worked when
a test that drives a write, an upload and a delete through the consumer
finds one INFO line for each in the log.

## Problems

- P1: a successful write, upload or delete in OpenViking logs nothing, so the consumer's log cannot show what it changed.

## Goals

- G1: each change the consumer makes in OpenViking leaves one INFO line naming the operation and the OpenViking URI.

## Outcomes

### O1: Each OpenViking write, upload and delete logs one INFO line
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/ov-sync-consumer/internal/consumer/openviking.go`, `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `applications/ov-sync-consumer/internal/consumer/fakes_test.go`
- checked by: a test that drives a write, an upload and a delete and counts the INFO lines naming each
- seen by: operator

## Could invalidate this plan

- none
