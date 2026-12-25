---
type: verdict
title: 'Verdict: pre-commit-untracked reviewer round 1'
description: 'reviewer verdict for round 1 of pre-commit-untracked: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T08:33:50+00:00'
slug: pre-commit-untracked
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. `just pre_commit` now calls
`scripts/pre_commit.sh`, which hands prek every tracked or untracked,
non-ignored file that exists on disk. The new test checks exactly what row r1
says should fail it. I re-ran the gates and they are green. I found nothing
that blocks.

## Checked

- Gates: I ran `loopctl gate stamp` from the worktree. pre_commit, cli_tests and
  rows r1, r2 and r3 all passed, stamp
  84a53c9f0fdc36139ce48742b945fa7b72d559823ec2a2201824f310e21b5d1e. The new
  files were untracked at the time, so the script checked them too.
- Script correctness: `git ls-files -z` with `read -d ''` and a quoted array
  copes with spaces and newlines in paths. `--exclude-standard` drops ignored
  files. `[ -e ]` drops tracked files deleted from disk. It also drops dangling
  symlinks, which is harmless because no hook in `.pre-commit-config.yaml`
  checks symlinks. just runs recipes from the justfile's directory, so the
  relative `scripts/` paths resolve even when called from a subdirectory. The
  loop's `.loop/config.toml` calls `just pre_commit`, not prek directly. An
  empty file list would need an empty repo, so it cannot happen here. 3627
  paths fit well inside ARG_MAX.
- CI: `.github/workflows/ci.yaml:42` runs `prek run --all-files` on a fresh
  checkout, which has no untracked files, so it needs no change.
- Row r1: I mutated the script in my head against the test. Dropping
  `--others` misses untracked.py. Dropping `--exclude-standard` lets
  ignored.py through. Dropping the `-e` check lets deleted.py through. Going
  back to `--all-files` fails `received[:2]`. Each mutation fails an
  assertion, and nothing mocks away the code under test (only prek is
  stubbed).
- Rows r2 and r3: both are gate commands, and both are green in the stamp
  above.
- Consistency: README.md:112 and the `.okf/components/*` lines that mention
  `just pre_commit` describe which hooks run. That is still true. The justfile
  comment and the script header state the reason for the change, which the
  code cannot say, so they meet minimal-comments, and the wording is plain.

## Findings

None.

## Notes

Running the gate on untracked files means a stray scratch file in the
checkout now fails `just pre_commit`. That is what the plan asks for.
