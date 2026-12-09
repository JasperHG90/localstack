---
type: verdict
title: 'Verdict: mlflow-removal reviewer round 2'
description: 'reviewer verdict for round 2 of mlflow-removal: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-08T15:49:28+00:00'
slug: mlflow-removal
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All three findings sent back are fixed. mlflow.md's "What remains" names both manual steps with the right commands, and ADR 0043 now carries a MUST for each. I checked the five KV paths and the ufw rule against main and both are right. The rewrap introduced one small rendering slip: the paragraph after the new list merges into the ufw bullet (f4). It is a one-line docs fix that needs no second look, so the verdict is fix.

## Checked

- gate_stamp mlflow-removal (my run): green, fingerprint d46066bd…, with pre_commit, cli_tests and rows r1, r6, r2 (29 tests), r3 (4 tests plus kmctl check) and r4 all passing, none cached. loopctl deferred its state commit because the primary checkout has an unstaged `.okf/proposals/index.md`. That is outside this ticket's worktree.
- f2: main's KV names are `default/mlflow/db`, `/bifrost` and `/config` in applications/secrets.tf, `default/mlflow/oidc` in infrastructure/secrets.tf, and `default/${each.key}/seaweedfs` for the `mlflow` key in storage. These are the same five paths mlflow.md lists. ADR 0043 says `vault kv metadata delete` **MUST** purge them after the applies, and gives the soft-delete reason.
- f1: main's `null_resource.firewall` map held `mlflow = { host = "192.168.2.29", rules = ["allow from 192.168.2.30 to any port 5050 proto tcp"] }`. The documented `sudo ufw delete allow from 192.168.2.30 to any port 5050 proto tcp` on orangepi4a matches that rule exactly. ADR 0043 has the matching MUST.
- f3: the only lines over 80 characters in mlflow.md and ADR 0043 are front matter descriptions and lines that hold one unbreakable link URL.
- ADR 0043 after the trim: Decision still lists the drop-everything MUST, the outright delete of terraform_data, the kmctl caller MUST and the SHOULD. Context, Who this affects, Consequences, Risks and Revisit when are all still there. kmctl check passes inside r3.
- The reworded mention of the earlier removed job ("as ADR 0036 did for the job it removed") is accurate and passes test_no_memex inside cli_tests.

## Findings

- f1 resolved: the ufw step is in mlflow.md "What remains" and in ADR 0043's Decision.
- f2 resolved: the KV purge of all five paths is in both files, and "Nothing on the cluster" is now qualified by "and two manual steps have run".
- f3 resolved: the paragraph is rewrapped.
- f4 (docs, non-blocking): in mlflow.md the paragraph about the pg_dumpall dumps, the GCS mirror and the kmctl caller starts on the line after the ufw bullet with no blank line, so it renders as part of that bullet. Put a blank line before "The nightly `pg_dumpall` dumps".

## Notes

None beyond the deferred state commit noted under Checked.
