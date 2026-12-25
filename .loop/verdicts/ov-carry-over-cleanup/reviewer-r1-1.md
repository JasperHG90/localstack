---
type: verdict
title: 'Verdict: ov-carry-over-cleanup reviewer round 1'
description: 'reviewer verdict for round 1 of ov-carry-over-cleanup: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T08:11:49+00:00'
slug: ov-carry-over-cleanup
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change removes every piece of ov-carry-over that the plan names: the job, the SeaweedFS user, its key and policy, the Vault KV write, the script, its test and the fake_rclone fixture. It also rewrites the live pages so they no longer mention it. The Terraform removal is clean, the guard test checks what row r1 asks for, and the rewritten pages are true. Nothing blocks the commit. r5 can only be judged after apply. See Notes for two steps that apply needs.

## Checked

- Gates: `loopctl gate stamp` in the worktree gave `stamp green: 72b5ba9f...`. pre_commit, cli_tests, and eval rows r1 to r4 all pass.
- Terraform: I ran `scripts/tf_block_diff.py` with 08957d0a's `deployments/applications` as the before side and the worktree as the after side. It reports five REMOVED blocks (`nomad_job.ov_carry_over`, `aws_iam_user`, `aws_iam_access_key` and `aws_iam_user_policy` `seaweedfs_carry_over`, and `vault_kv_secret_v2.ov_carry_over_seaweedfs_credentials`) and one CHANGED `locals`, which is only the comment edit about the `openviking` bucket. No other block changed. No reference to the removed resources is left, and tf_validate passes.
- The footer said "7 differing block(s)" while listing 6 headers. That is not a bug in this change. `main()` in `scripts/tf_block_diff.py` sums `lost` and `gained` `(header, body)` pairs, so a CHANGED block counts twice (5 + 2 = 7). The exit code is correct. Only the footer's wording is loose. See Notes.
- Row r1: I read `cli/tests/test_no_ov_carry_over.py`. It scans `git ls-files`, skipping `.loop/`, `.okf/decisions/` and `.okf/handoffs/`. It flags path names and line text that match `carry[-_ ]over` in any case. It skips `.okf/log.md` lines that already existed at 08957d0a, and allows a line only once the ADR 0022 file name is cut from it. It asserts the four files are deleted. `test_the_scan_reads_the_kept_files` opens the ADR and log.md, which covers "the test never opens a kept file". `test_a_link_to_adr_0022...` shows that a link plus other prose still fails. Every clause of fails_when is asserted. Pinning BASE matches test_no_memex.py.
- My own grep for `carry[-_ ]over` outside the kept history finds only ADR 0022 links (openviking-service.md:74, summary.md:77) and old log lines (134-136, 196, 201), and all of those were present at BASE.
- Consistency: in openviking-service.md, the new claim that only OpenViking and the restore user can write `openviking-v2` holds. `local.buckets["openviking-v2"]` has the single writer `openviking`, restore has `s3:*` on the durable list, backup is read-only, and the infrastructure keyless jobs (tempo, loki, registry, ov-sync-consumer) do not reach it. In docs/reference/openviking.md, "Only the backup and restore keys reach the bucket" matches `seaweedfs_durable_buckets`. The deployment-layers, terraform-roots, placement and radxa pages, plus the openviking README, now list jobs correctly. No anchor links to the renamed "Carry-over from the old store" heading.
- Diagram: data.drawio drops the `ov_carry_over` vertex and the `e_carry` edge. I viewed the re-exported PNG: neither the box nor the edge is left, and the layout is intact.
- No log line and no new ADR is correct under .claude/rules/okf-bundle.md. No concept was created, renamed, deprecated or removed, only edited, so the log gets no line. ADR 0022's Consequences (lines 59-60) already says the user, key and job go after the operator signs off. This ticket carries out that recorded choice and makes no new one. The summary still holds (its ADR 0022 line is in the past tense), so the ack is right, and kmctl check passes.

## Findings

None.

## Notes

What apply must check for r5:

1. Account for every line of the applications plan before apply. It must destroy exactly the five objects above. The mlflow-tracing creates (landed but not yet applied) will appear too. They are creates, not destroys or changes, but name them when you judge r5.
2. Vault: `vault_kv_secret_v2` does not set `delete_all_versions`, and by default destroy only soft-deletes the latest version. The metadata and the deleted version stay, and `vault kv undelete` can bring them back. To meet "Vault has no default/ov-carry-over/seaweedfs", run `vault kv metadata delete secret/default/ov-carry-over/seaweedfs` after apply, as ADR 0036 did for memex. Then confirm `vault kv metadata get` returns nothing.
3. Nomad: `nomad_job` destroy deregisters without purging (purge_on_destroy is unset). `nomad job status ov-carry-over` will still show a dead job until GC runs. Either run `nomad job stop -purge ov-carry-over` or wait for GC before checking.
4. Before and after apply, compare object counts in `openviking` and `openviking-v2`. Check that the old access key gets AccessDenied or InvalidAccessKeyId from SeaweedFS.

Pre-existing issue, outside this plan's scope: `scripts/tf_block_diff.py`'s footer counts a CHANGED block twice, so "N differing block(s)" can be more than the number of headers printed. This is a wording problem, not a correctness one: the exit code and per-block output are right. A small separate fix is to count headers (`len(headers)`) or relabel the footer as body differences. I did not raise it against this ticket because the file is not in the plan's touches.
