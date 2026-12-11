---
type: verdict
title: 'Verdict: tf-validate-offline reviewer round 1'
description: 'reviewer verdict for round 1 of tf-validate-offline: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T17:58:48+00:00'
slug: tf-validate-offline
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. A fresh root inits with `-plugin-dir` from a shared directory and reaches the registry only on a miss, filling through a private `fill.*` staging directory that is renamed in. Lock-file version and hash pins still hold. The gates and all six eval rows are green on my own stamp. Two non-blocking findings: the first init's hidden stderr mislabels non-miss failures, and no test checks the rename and keep-existing semantics.

## Checked

- Read `git diff --cached` in the worktree and the three changed files in full against the plan and the signed rows.
- `gate_stamp tf-validate-offline`: green, fingerprint d7cf4247...; pre_commit exit 0, cli_tests exit 0, r1 to r6 all passed (r6 ran 2 tests).
- Ran the real script myself against a lockless copy of both roots (under ~/.cache, cleaned up), with HTTPS_PROXY/HTTP_PROXY set to a closed port. Both offline inits succeeded in about 1.5 s, and `.terraform/providers` symlinked into `~/.cache/tf-validate/plugins`. Validate then failed only on the missing `.ssh/id_rsa` that `just worktree_setup` provides in a real worktree, so this was not a script failure.
- Row r1: the exact-call-list assertion fails on any networked init or extra call. Row r2: it asserts the staging path is a `fill.*` sibling of plugins, the full call order, that the entry landed and that no staging is left. Row r3: the stub writes the entry into staging and then fails, and the test asserts the entry is absent from plugins with no staging and no `.terraform/`, so a move-before-check bug would fail it. Rows r4 and r5 use real terraform with a dead proxy. r4 would install 1.1.0 if the lock were ignored, and r5 differs from r4 only in the tampered bytes, so its red comes from the hash check. Row r6: it checks the old and recent staging by mtime at maxdepth 1.
- Concurrency: `mv -T` onto an existing non-empty platform directory fails and is ignored, so a second filler keeps the first entry. Staging is per-run `mktemp -d`. The cleanup only removes `fill.*` older than 1440 minutes.
- The removed test `test_failed_init_removes_the_terraform_dir_it_created` is covered by r3 and r5, which both assert no `.terraform/` is left.
- Consistency: the `.okf/components/terraform-roots.md` paragraph matches the script, including the XDG path, staging, never replacing entries and the cost of deleting the directory. `scripts/tf_validate.sh` is already in its `sources`. The script header comment is a file-header block allowed by minimal-comments. The moved "broken init" comment still describes the cleanup below it.

## Findings

- f1 (design, non-blocking): `init "$d" -plugin-dir=... 2>/dev/null` hides every first-init error. A syntax error, or a cached entry whose bytes fail a lock file's hash, prints "providers not in ... fetching from the registry" and runs a networked init. The exit code stays correct because the second init shows the real error. But the message is false in those cases, and with the registry down the operator sees a fetch failure first. A plain fix would keep stderr or word the message as "offline init failed". I trust a plain fix.
- f2 (test-strength, non-blocking): the plan's case for a whole shared directory rests on whole-directory renames that never replace an entry. The stubs would pass an implementation that copied or overwrote entries. A stub test that pre-seeds the entry with different bytes and asserts they survive a fill would pin it.

## Notes

The script uses `mv -T`, a GNU coreutils flag. Every place this gate runs (the Linux devcontainer, ticket_land worktrees and the CI runner) has GNU mv, and nothing in the repo runs it on macOS. This is not a defect today, so I record no finding for it.
