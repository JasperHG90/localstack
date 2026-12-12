---
type: verdict
title: 'Verdict: nomad-alloc-logs-readable reviewer round 1'
description: 'reviewer verdict for round 1 of nomad-alloc-logs-readable: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T19:39:44+00:00'
slug: nomad-alloc-logs-readable
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change adds `read-logs` to the default-namespace capabilities of `nomad_acl_policy.deploy` and nothing else in Terraform. It fixes the stale `###` comment, which had called `dispatch-job` and `read-logs` withheld. It updates the three knowledge and doc pages the plan names. The gates and eval rows r1 and r2 pass on my own stamp. The plan half of r3 holds: the saved targeted plan changes only `nomad_acl_policy.deploy`, and only by `+ "read-logs",`. The live half of r3 (alloc log reads after apply) is still pending and gets checked after landing. Pass.

## Checked

- My own `gate_stamp nomad-alloc-logs-readable` came back green, fingerprint 0b6eb5d0…: pre_commit exit 0, cli_tests exit 0, r1 exit 0 (10 tests), r2 exit 0 (4 tests plus `kmctl check`).
- I read the staged diff (`git diff --cached`) and `deployments/infrastructure/machine_roles.tf` lines 60-135. The heredoc edit is one added line. The comment fix is in `###` lines outside the heredoc, so it writes nothing to state, as terraform-file-layout.md requires. The stale `grafana` mention inside the heredoc comment was left alone, which is also correct under that rule. The new comment states a reason the code cannot give: it says who receives the token and why `read-logs` adds no reach beyond `submit-job`. That reason is sound, because submit-job can already replace any job with one that prints what it can read. minimal-comments.md is met.
- I read the plan output at /tmp/claude-1000/s/982613833943/scratchpad/nalr.plan.txt. It shows `Plan: 0 to add, 1 to change, 0 to destroy`, an in-place update of `nomad_acl_policy.deploy`, and a single `+ "read-logs",` inside rules_hcl. That covers the plan half of r3. The live half (exit 0 for `nomad alloc logs -tail -n 1` on the radxa allocs and the alloy task on each other node) is pending until the apply after landing.
- r1: I read `cli/tests/test_nomad_deploy_policy.py`. It pulls the deploy block's heredoc out by its header and strips `#` comments. It then asserts three things: `read-logs` is in the `namespace "default"` capabilities, the eight kept capabilities are a subset, and none of the five withheld names appear quoted anywhere in the rules (so a second namespace block would also be caught). A parametrized check refuses any `node`, `agent` or `operator` block. Each part of fails_when trips one of these assertions, and a missing block or heredoc calls `pytest.fail` instead of passing quietly.
- r2: the docs tests check four things: the `###` withheld clause names neither `read-logs` nor `dispatch-job`, and the test fails if that clause disappears; the terraform-roots bullet names `` `read-logs` ``; neither gcs-backups page says "cannot read alloc logs", with whitespace normalized so a line wrap cannot hide the phrase; and `kmctl check` is chained in the row command. That matches fails_when.
- Consistency: I grepped `docs/`, `.okf/` and `cli/src` for "alloc logs" and "cannot read … log". The how-to pages that tell the reader to run `nomad alloc logs` are now accurate. The one other "cannot read alloc logs" sentence is in a historical spike (`.loop/spikes/seaweedfs-workload-identity/6`), which is a record of its time and correctly left unedited. The new gcs-backups reference reason ("so the job's status says which step failed") is true and plain.
- No checklist lines were printed for this round.

## Findings

None.

## Notes

The reflowed paragraph in `.okf/components/gcs-backups.md` leaves one short line ("restore". No listing is piped into another). That is cosmetic, not worth a round.
