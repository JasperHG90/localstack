---
type: verdict
title: 'Verdict: pre-commit-untracked plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of pre-commit-untracked: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T08:23:01+00:00'
slug: pre-commit-untracked
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. The premise is true: prek's `--all-files` skips untracked files. Passing every file with `--files` selects the same hooks and adds the untracked files.

## Checked

- **The premise holds.** In a scratch repo with prek 0.5.6, `prek run --all-files` passed only the tracked files to an `echo` hook, and an untracked `untracked.py` got no hooks. `prek run --files tracked.txt untracked.py ...` passed all of them.
- **`pass_filenames: false` hooks behave the same under `--files`.** A `pass_filenames: false` hook with `files: '\.py$'` was skipped under `--all-files` (it only matched the untracked file) and ran under `--files`. Hooks such as terraform-fmt, terraform-validate, mypy, openviking-config and ov-sync-consumer-go still run when a matching file is in the list, and with every file passed, one always is. No hook in `.pre-commit-config.yaml` sets `always_run` or relies on `--all-files` in any other way.
- **seed_worktree output stays out.** `.ssh` and `**/vars/prod.tfvars` are gitignored. `git ls-files -o --exclude-standard` in the live linked worktree `workspace.worktrees/ov-sync-consumer-skip-binary`, which has the `.ssh` symlink, lists nothing, so detect-private-key never sees the key.
- **ARG_MAX is not close.** The tracked paths take 228,340 bytes against a 2,097,152-byte ARG_MAX, and the environment is about 6 KB. No tracked path has a space in it. There are no submodules. The one tracked symlink, CLAUDE.md, is already in today's list.
- **Deleted files.** prek already warns about a path that does not exist and ignores it, so filtering by existence costs nothing and does no harm.
- **Facts match the prose.** P1, G1 and O1 match the Intent. O1 can ship alone as a behaviour. Its touches cover the justfile, the new script and the new test the prose names. needs: none is correct.

## Findings

None.
