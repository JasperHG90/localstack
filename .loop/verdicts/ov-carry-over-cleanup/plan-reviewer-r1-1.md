---
type: verdict
title: 'Verdict: ov-carry-over-cleanup plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of ov-carry-over-cleanup: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T07:54:12+00:00'
slug: ov-carry-over-cleanup
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The plan holds up. Every carry-over resource is standalone (its own
`aws_iam_user`, `aws_iam_access_key` and `aws_iam_user_policy` outside the
`local.buckets` for_each, one `vault_kv_secret_v2`, one `nomad_job`), and
nothing else in either root, bootstrap, scripts or CI points at them. The one
mismatch is a file the prose names but `touches` leaves out.

## Checked

- `git grep -i 'carry[ _-]over'` across tracked files outside `.loop/`. Live
  hits are only in files the plan names: the three Terraform files, the job,
  the script, the test, the fixture, docs/reference/openviking.md,
  .okf/components/{openviking-service,seaweedfs,terraform-roots}.md,
  .okf/nodes/{placement,radxa-dragon-q6a}.md,
  .okf/architecture/{deployment-layers.md,cluster-c4/data.drawio}, and
  .okf/summary.md. One more is the openviking image README (p1). Kept hits are
  ADR 0022, .okf/decisions/index.md, two handoffs and past .okf/log.md lines,
  which matches the r1 allowlist.
- storage.tf: the carry-over user is not in `local.buckets` or
  `seaweedfs_durable_buckets`. The backup and restore policies iterate the
  durable list and do not reference it, so removing it changes no other
  policy. The mentions at lines 49 and 76 are `#`/`###` comments outside
  `jsonencode`, so editing them changes no state.
- services.tf: `nomad_job.ov_carry_over` is the only consumer of the Vault
  path. `data.consul_service.seaweedfs` has many other users and stays.
- No infrastructure-root Vault role, policy, Consul intention or restore/backup
  job names the carry-over user or path.
- `fake_rclone.py` is used only by test_ov_carry_over.py.
- test_cluster_c4.py checks that every deployed job has a box. Removing the job
  and its `ov_carry_over` box (and the `e_carry` edge) together keeps it
  green. The PNG has to be re-exported (drawio is at /usr/bin/drawio).
- Compared against the memex-removal precedent (test_no_memex.py).

## Findings

- p1: the outcome's `touches` leaves out
  deployments/applications/services/openviking/README.md. The prose says this
  README drops the job, and r1 cannot pass until it does. Add it to O1's
  touches.

## Notes

These are not findings, and building will settle them faster:
- Live pages that cite ADR 0022 by path (summary.md:77, seaweedfs.md,
  openviking-service.md) contain "carry-over" in the file name, so r1 makes
  them drop the link. The decisions index still links the ADR. A new
  .okf/log.md line for this change also cannot name the job, because r1 keeps
  only past lines. test_no_memex allowed new lines that cite its removal ADR.
  This plan adds no ADR, so the test has to phrase or allow that line some
  other way.
- r5: if mlflow-tracing is merged but not yet applied when this applies, the
  plan will also list its creates. Read "any other destroy or change" with
  that in mind.
