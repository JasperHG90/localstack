---
type: plan
title: 'Plan: ov-carry-over-cleanup'
description: Remove the ov-carry-over job, its SeaweedFS user and policy, its Vault key, its script, tests and docs, now that the operator no longer needs it.
slug: ov-carry-over-cleanup
epic: ov-reset
depends_on: [ov-carry-over]
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/2.2.2.dev1+gd84319696
  at: '2026-10-20T16:54:46+00:00'
---

# ov-carry-over-cleanup

Relayed from: ov-carry-over, whose plan leaves removing its helpers to a
follow-up once the operator has checked the carried content.

## Intent

`ov-carry-over` added a parameterized Nomad job
(`deployments/applications/services/ov-carry-over.hcl`), a SeaweedFS user
that can read the old `openviking` bucket and write `openviking-v2`
(`deployments/applications/storage.tf`), that user's key in Vault
(`deployments/applications/secrets.tf`), the script the job runs
(`scripts/ov_carry_over.py`) and its tests (`cli/tests/test_ov_carry_over.py`,
`cli/tests/fixtures/fake_rclone.py`). The operator asked on 2026-11-30 for it
to be removed from the cluster, which is the sign-off the stub waited for.
Nothing needs it now, and the key is a standing write path into
`openviking-v2`.

Remove all of it, and every mention outside the history that is kept as
written: decision records (ADR 0022 stays, as written), `.okf/log.md`'s past
lines, handoffs, and `.loop/`. Pages that describe the cluster today
(`docs/reference/openviking.md`, `deployments/applications/services/openviking/README.md`, `.okf/components/`, `.okf/nodes/`,
`.okf/architecture/`, `.okf/summary.md`, the OpenViking image README) drop
it.

Out of scope: the old `openviking` bucket and the unused `openviking_data`
host volume. They are data, not the carry-over's helpers, and deleting them
is its own decision.

It worked when, after the apply, `nomad job status ov-carry-over` finds no
job, the old key no longer authenticates to SeaweedFS, Vault has no
`default/ov-carry-over/seaweedfs`, and the `openviking` and `openviking-v2`
object counts are unchanged.

## Problems

- P1: A job, a SeaweedFS user with write access to `openviking-v2`, its Vault key, a script, tests and docs remain for a one-off copy that is finished.

## Goals

- G1: The cluster and the repository hold nothing of ov-carry-over except the history kept as written.

## Outcomes

### O1: Both the code and the cluster drop ov-carry-over, and no live page mentions it
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/applications/services/ov-carry-over.hcl`, `deployments/applications/storage.tf`, `deployments/applications/secrets.tf`, `scripts/ov_carry_over.py`, `cli/tests/test_ov_carry_over.py`, `cli/tests/fixtures/fake_rclone.py`, `docs/reference/openviking.md`, `deployments/applications/services/openviking/README.md`, `.okf/components/`, `.okf/nodes/`, `.okf/architecture/`, `.okf/summary.md`, `new:cli/tests/test_no_ov_carry_over.py`
- checked by: a new `new:cli/tests/test_no_ov_carry_over.py` that scans tracked files outside the kept history, `scripts/tf_validate.sh`, and after apply the checks in the intent
- seen by: operator

## Could invalidate this plan

- none
