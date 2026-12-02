---
type: verdict
title: 'Verdict: live-names-from-tfvars reviewer round 1'
description: 'reviewer verdict for round 1 of live-names-from-tfvars: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-02T10:48:59+00:00'
slug: live-names-from-tfvars
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. Both applications files match the
pre-scrub commit c48dc681 byte for byte. The two Grafana files hold one
placeholder each and render to their pre-scrub text with the value from the
git-ignored prod.tfvars. No tracked file outside `.loop/` names either
client key. Both plans show no change to `nomad_job.bifrost` or
`nomad_job.grafana`. The one finding is two `.okf` pages that still give the
scrubbed Vault path for the hand-seeded Ollama secret. It is a docs fix and
does not need to come back to me.

## Checked

- Diff: the worktree's staged changes against HEAD (main has no
  `deployments/` changes past HEAD). I read all seven changed files around
  each hunk.
- r2 (judgment): `git diff --no-index` of `git show c48dc681:<path>`
  against the worktree copy reports identical for
  `deployments/applications/services.tf` and
  `deployments/applications/services/bifrost.hcl`. The infrastructure
  `services.tf` differs from c48dc681 only on the two `replace()` lines
  (numstat 2/2). A Python script run with `-I` read the real value from
  `deployments/infrastructure/vars/prod.tfvars` and printed only booleans
  and counts. Results: the variable is set; the value has no `$`, `{` or
  backslash; each Grafana file has exactly one placeholder; each rendered
  file equals its c48dc681 text; a case-insensitive search of every tracked
  file outside `.loop/` finds neither key name; `git check-ignore` confirms
  prod.tfvars is ignored. The main checkout's prod.tfvars is the same file
  and sets the variable too. Terraform's `replace()` treats an unslashed
  search string as a literal, so the `|` in the value passes through as is.
- r3 (judgment): I ran `terraform plan -lock=false` with `vars/prod.tfvars`
  in both roots of the worktree and kept only the resource summary lines.
  Applications: `nomad_job.ov_sync_consumer will be created`, `Plan: 1 to
  add, 0 to change, 0 to destroy`, with no bifrost entry. Infrastructure: 15
  `null_resource.firewall[...] must be replaced` and nothing else, `Plan: 15
  to add, 0 to change, 15 to destroy`. Grafana is not listed. Both match the
  builder's report.
- r1: `loopctl gate stamp` from the worktree: `pass gate pre_commit`, `pass
  gate cli_tests`, `pass eval-row r1`, `stamp green:
  6957fcfb342a2bf0fd1340da7b46a3338559348c591d7a4adcf724c8dcc2831f`.
- Consistency: the new variable's description and the `.example` comment
  are accurate, and the sample value is neutral. I searched `docs/`, `.okf/`
  and README for the old and new names and found f1.

## Findings

- f1: `.okf/components/bifrost.md:50` (the "Hand-seeded, not in Terraform"
  row) and `.okf/components/terraform-roots.md:156` (Apply order) still name
  `ollama-work`. In c48dc681 those lines named the restored provider key
  path. Now that the applications root again reads that path, a reader who
  seeds Vault from these pages on a fresh cluster would write the wrong
  secret. Restore the two lines to their pre-scrub text. The operator has
  said the provider key's name may stay public.

## Notes

`docs/reference/gcs-backups.md` lists only two infrastructure variables.
That was already out of date before this ticket (it lacks
`telegram_alert_chat_id`) and covers backups only, so I did not raise it.
