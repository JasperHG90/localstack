---
type: verdict
title: 'Verdict: ov-sync-consumer-v0-2-2 reviewer round 1'
description: 'reviewer verdict for round 1 of ov-sync-consumer-v0-2-2: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-02T15:32:29+00:00'
slug: ov-sync-consumer-v0-2-2
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change moves the ov-sync-consumer image from v0.2.1 to v0.2.2 on the one
`ov_sync_consumer_image` line in each Terraform root and touches nothing else.
Both plans change only the job that carries the image. The gates are green.

## Checked

- Diff: the staged tree changes only `deployments/applications/services.tf:716`
  and `deployments/infrastructure/services.tf:651`, each the image string. The
  comments above both lines still hold: the justfile reads the applications
  line and `_check-tag` refuses when the infrastructure line differs, and the
  two lines now match.
- `git grep` outside `.loop/`: no `ov-sync-consumer:v0.2.1` is left. The other
  `v0.2.1` mentions (`.okf/components/ov-sync-consumer.md:252`,
  `docs/reference/nats.md:58,71`, `stream.go:20`) are history of the record
  bucket move and stay true. `embark:v0.2.1` is another image.
- r1: the command counts `ov-sync-consumer:v0.2.2` in `.tf` files under
  `deployments/` and needs exactly 2, then fails on any `v0.2.1` there. That
  asserts the row's fails_when.
- r2: runs pre-commit, the CLI tests and `kmctl check`, as fails_when says.
- `loopctl gate stamp` from the worktree, my run: pass pre_commit, pass
  cli_tests, pass r1, pass r2; "stamp green:
  7daf2151eca2778e216449d46a49dc8393cf3146bbe204a3c9077e692c736f2c".
- r3 (judgment): I re-ran `terraform plan -lock=false` in both roots. The
  applications root shows `Plan: 0 to add, 1 to change, 0 to destroy`, only
  `nomad_job.ov_sync_consumer`. The infrastructure root shows `Plan: 15 to add,
  1 to change, 15 to destroy`: `nomad_job.seaweedfs` in place plus the 15
  `null_resource.firewall` replacements that run on every apply. Inside each
  job the jobspec diff is the image line alone, and the other marked
  attributes (allocation_ids, modify_index, region, status) are computed. r3
  holds.

## Findings

None.

## Notes

The v0.2.2 image is built locally and not pushed. The operator must push it
(`just push` in `applications/ov-sync-consumer`) before the apply, or both
jobs fail to pull.
