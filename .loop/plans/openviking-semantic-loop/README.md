---
type: plan
title: 'Plan: openviking-semantic-loop'
description: Stop OpenViking v0.5.6 throwing away paid model results when a folder lock is busy, by patching the derived image, and cut VLM client retries to one.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T11:26:58+00:00'
slug: openviking-semantic-loop
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openviking-semantic-loop

Relayed from: none

## Intent

On 2026-11-30 OpenViking called Bifrost 40-75 times a minute for hours
(`inkling-2-small` overviews plus their embeddings), all under the
`openviking` key, and the traffic stopped when the job was stopped. The source
read in spike:openviking-semantic-loop/1 and spike:openviking-semantic-loop/2
found the waste. Two lock calls in storage/abstract_overview.py (:581, the
summary-file write, and :852, the child snapshot) wait 0 seconds. The first
comes after the overview model call: on a miss the directory result is
swallowed (semantic_executor.py:1721-1738), and on the memory path the whole
message is requeued (semantic_processor.py:883-890) and pays again. A
recursive job also requeues on a :852 miss after its children's summaries
were paid. The 1 s wait at semantic_processor.py:442 only skips a parent
freshness check and loses nothing, so it stays. The upward
refresh of parent folders is OpenViking's design and stays as it is
(operator, 2026-11-30: keep paid results, leave the design).

Change: the derived image (`deployments/applications/services/openviking/Dockerfile.openviking`)
applies a patch to the installed OpenViking 0.5.6 that gives both lock calls a
30 s wait, so a job that already holds model results waits for a busy lock
instead of requeuing or dropping them (installing and purging `patch` in the
build, since the base image has none), and `deployments/applications/services/openviking/ov.conf.json`
sets `vlm.max_retries` to 1 (default 3). The image tag moves to
`v0.5.6-2` in `deployments/applications/services.tf`. The three behaviours are
reported upstream by the operator.

It worked when, after the patched job has run on the backlog, the observer's
Semantic `Requeued` count stays at 0 or grows only on circuit-breaker opens,
and Bifrost shows each folder overview prompt once per change.

## Problems

- P1: OpenViking 0.5.6 pays for model calls and then discards them when a folder lock is busy for more than a second, so busy periods cost several times the calls they need.

## Goals

- G1: Every model result OpenViking pays for is either written or lost only to a real failure, not to a short lock wait.

## Outcomes

### O1: The derived image waits for a busy folder lock instead of requeuing or dropping a paid result, and VLM retries drop to one
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/openviking/Dockerfile.openviking`, `new:deployments/applications/services/openviking/keep-paid-results.patch`, `deployments/applications/services/openviking/ov.conf.json`, `deployments/applications/services/openviking/justfile`, `deployments/applications/services/openviking/README.md`, `deployments/applications/services.tf`, `cli/tests/test_openviking_version.py`, `.okf/components/openviking-service.md`, `new:cli/tests/test_openviking_keep_paid_results.py`
- checked by: a new `new:cli/tests/test_openviking_keep_paid_results.py` that checks the patch, Dockerfile and config, `just verify` in the image folder running a check that the patched lock paths wait, and after deploy the Requeued count and Bifrost prompt counts
- seen by: operator

## Could invalidate this plan

- R1: A bounded wait might not keep paid results if the lock were taken after the model calls or split across them. Settled by spike:openviking-semantic-loop/2: the job lock comes before any model call, every loss goes through the two timeout-0 calls in abstract_overview.py, and a 30 s wait there applies with `patch -p1` to the v0.5.6-1 image and imports cleanly; no lock is held across the calls, so no result caching is needed.
