---
type: verdict
title: 'Verdict: ov-sync-consumer-real-names reviewer round 3'
description: 'reviewer verdict for round 3 of ov-sync-consumer-real-names: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-02T11:22:51+00:00'
slug: ov-sync-consumer-real-names
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

Both findings sent back are fixed. The live-names-from-tfvars merge
restores the Bifrost secret path, env var and Grafana filter, and both
services.tf files now differ from main only by the v0.2.1 image tag. No
client or ticket name is left in the branch diff, main's history or this
ticket's loop files. The gates are green. The renumber to ADR 0041 left
one stale link label on the component page (f6). It is a one-word fix, so
it does not need another round.

## Checked

- Gates: `loopctl gate stamp` from the worktree printed `stamp green:
  dc5ba740a11e90def069e515a04acc9ae47e48ee27bf16559ad53d64786d9051`, with
  pre_commit, cli_tests and rows r1 to r7 (with r6b) all passing.
- Scope: the worktree's HEAD (78cec62e) is an ancestor of main. The only
  commits on main after it are loop bookkeeping. The staged change against
  HEAD touches only this ticket's files: the Go package and testdata, the
  justfile, main.go, stream.go, two docs/reference pages, the component
  page, ADR 0041 and its index and log lines, and the two services.tf files.
  `git diff main` on `deployments/` shows only the two image tag lines.
- Round-tree diff r2 to r3 outside main's own merged content: no Go change.
  The only change to this ticket's files is the ADR link on the component
  page, which is f6.
- ADR 0041: the file exists, it is indexed, the component page link target
  resolves, its body from Context on is 182 words, and `kmctl check` printed
  `all checks passed`.
- Names: case-insensitive word grep with the briefing's pattern over the
  staged diff found 0 hits, and over `git log -p main` also 0. The ticket's
  plans, evals, events, spikes, tickets and verdicts files matched nothing.
  `git grep` on main matched only two PNG files, which is binary noise.
- f5: main's 10bd3d8a changes bifrost.hcl, both services.tf files, the
  Grafana alert and panel, variables.tf and prod.tfvars.example. The Vault
  path in applications services.tf reads the live pre-scrub path again.

## Findings

- f1, resolved in round 2. Nothing in this round changed it.
- f2, resolved in round 2. Nothing in this round changed it.
- f3, resolved in round 2. Nothing in this round changed it.
- f4, resolved. On 2026-12-02 the operator decided that the one string left
  in that event, the Bifrost provider key's name, may stay public. The name
  grep over main's history finds no client or ticket name.
- f5, resolved by the live-names-from-tfvars merge (10bd3d8a), which reads
  the live names from git-ignored prod.tfvars variables. This branch's
  services.tf files change only the image tag.
- f6, open, docs, not blocking. `.okf/components/ov-sync-consumer.md:162`
  reads `[decision 0040](/decisions/0041-...)`. The renumber updated the
  target but not the label, so a reader is sent to main's 0040, the kmctl
  audit decision. Change the label to `decision 0041`.
