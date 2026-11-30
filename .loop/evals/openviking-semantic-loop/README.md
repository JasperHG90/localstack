---
type: eval
title: 'Eval: openviking-semantic-loop'
description: 'Definition of done for openviking-semantic-loop: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T11:44:14+00:00'
slug: openviking-semantic-loop
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 45693d10e7402224a41729f9983132fe664f48df8f1e288354b7d24b148d5dd0
  at: '2026-11-30T11:44:14+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the derived OpenViking image applies keep-paid-results.patch, which gives both timeout-0 lock calls in openviking/storage/abstract_overview.py a bounded wait, the build fails if the patch does not apply, ov.conf.json sets vlm.max_retries to 1, and services.tf and the justfile name the new v0.5.6-2 tag
  Fails when: the patch file is missing or leaves either pathlock_acquire_exact_batch call without timeout_secs, the Dockerfile does not apply it with patch -p1 under /app/.venv site-packages (or would continue on a failed apply), vlm.max_retries is not 1, or openviking_image is not ghcr.io/jasperhg90/openviking:v0.5.6-2
- r2: both Terraform roots format and validate, and the other repo hooks pass, including the OpenViking config check
  Fails when: just pre_commit exits nonzero
- r3: the CLI suite passes
  Fails when: any test in cli/tests fails
- r4: the knowledge bundle stays consistent
  Fails when: kmctl check reports an error
- r5 (judgment): the built image runs the patched code: `just verify` in the openviking image folder imports the patched module and finds timeout_secs on both calls, and after deploy the Semantic Requeued count stays flat or grows only with circuit-breaker opens while Bifrost shows each overview prompt once per change
  Fails when: just verify fails, or after deploy Requeued keeps climbing with lock misses, or Bifrost shows the same overview prompt paid more than once for one change
