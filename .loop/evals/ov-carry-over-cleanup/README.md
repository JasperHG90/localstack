---
type: eval
title: 'Eval: ov-carry-over-cleanup'
description: 'Definition of done for ov-carry-over-cleanup: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T07:54:49+00:00'
slug: ov-carry-over-cleanup
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: f1027ee3a3fd4f08abc5d834a3bd11884f27d1242cf81ba23104503cc2cb2667
  at: '2026-11-30T07:54:49+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: no tracked file outside the kept history (everything under .loop/, .okf/decisions/ including its index, .okf/handoffs/, past lines of .okf/log.md, and the guard test itself) mentions ov-carry-over or ov_carry_over in any case, except a line whose only mention is a link to ADR 0022's file (decisions/0022-openviking-carry-over-copies-storage-and-re-indexes.md); the job, script, test and fixture files are gone; and the scan really reads the files it allows
  Fails when: a tracked file outside the kept history contains 'carry-over', 'carry_over' or 'carry over' (case-insensitive) other than inside a link to ADR 0022's file, or services/ov-carry-over.hcl, scripts/ov_carry_over.py, cli/tests/test_ov_carry_over.py or cli/tests/fixtures/fake_rclone.py still exists, or the test never opens a kept file
- r2: the applications root formats and validates with the job, the SeaweedFS user, its key, its policy and the Vault write removed
  Fails when: terraform fmt -check or scripts/tf_validate.sh fails
- r3: the whole CLI suite passes without the carry-over test
  Fails when: any test in cli/tests fails
- r4: the knowledge bundle and docs indexes stay consistent and the summary still matches
  Fails when: kmctl check reports an error
- r5 (judgment): after applying the applications root, the cluster holds nothing of ov-carry-over and no data moved: the plan before apply destroys only nomad_job.ov_carry_over, the SeaweedFS user, its access key and policy, and the Vault KV write, beside the always-run firewall rules; afterwards nomad finds no ov-carry-over job, Vault has no default/ov-carry-over/seaweedfs, and the openviking and openviking-v2 buckets keep their object counts
  Fails when: the plan lists any other destroy or change, or any of those objects still exists, or either bucket's object count changes
