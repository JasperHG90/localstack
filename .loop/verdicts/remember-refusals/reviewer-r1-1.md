---
type: verdict
title: 'Verdict: remember-refusals reviewer round 1'
description: 'reviewer verdict for round 1 of remember-refusals: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T12:29:21+00:00'
slug: remember-refusals
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. Names that Nomad's list, the logs or `up` hold are accepted, unknown names are refused with the places searched, and one refusal lists every input problem. I found nothing that needs a fix.

## Checked

- Gates: `gate_stamp` is green on fingerprint d59ea57a (pre_commit, cli_tests, r1 to r15). `go vet`, `gofmt -l` and `go test ./...` also pass in docker on a read-only mount of the worktree.
- `TestRealOpenObserve`: run by me against a throwaway openobserve/openobserve:v1.2.0. It passes, including the node known only from `up` and the injected node name.
- Eval rows: read each row's test against its `fails_when`, then ran 18 mutants in a copy outside the repository. 17 were caught: prefix match, no Nomad lookup, no nil check on Nomad, any job's instance as a node, unescaped names (job and node), a failing place deciding (two ways), shown errors not recorded, unshown errors recorded, looked-up lines recorded, searched lines not recorded, metric text not recorded, byte counting, secret check on text only, no copy check on fix, a comma cutting a description. The survivor is in Notes. r15 was not mutated; I read its test and it runs in the stamp.
- Shown text: `hasLogs` and `isUpTarget` use `logLines` and `series`, which record nothing. `Known` calls `failed` only on the path that returns those errors.
- Secrets and copies: the checks are unchanged, and always run before the lookups. The secret message is fixed text.
- `searchLogs` and `queryMetrics`: compared with the old code by reading. Queries, windows, limits, messages and recorded text are the same.
- Consistency: `prometheus.yml` sets `instance` to the host name for job `node`, as the lookup needs. The README bullet and docstrings match the code. The reworded descriptions keep their meaning.

## Findings

None.

## Notes

- One mutant survived: searching one day of logs instead of three. The loop existed before, and no eval row asks for a test of it.
- When OpenObserve hangs rather than refuses, each unknown entry in `about` can wait for two timeouts of 30 seconds. All entries are now checked, so five would take up to five of the task's eight minutes.
- `TestNoToolDescriptionIsCutShort` would miss a description with an escaped quote before the comma. None exists today.
