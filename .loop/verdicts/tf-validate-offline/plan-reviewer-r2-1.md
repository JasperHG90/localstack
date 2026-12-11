---
type: verdict
title: 'Verdict: tf-validate-offline plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of tf-validate-offline: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T17:46:20+00:00'
slug: tf-validate-offline
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revised plan closes p1. Fills now go into a private staging directory. Each finished provider platform directory is then renamed into a shared directory that only this script writes. An existing entry is kept and never replaced. So a fill that is cut off, or two fills at once, can leave only a staging directory behind, never a partial shared entry. I found no new risk that could break the plan.

## Checked

- I re-read the plan, and spike 5's README, script and stdout. A fill that fails with the registry unreachable leaves no files in the shared directory and removes its staging directory. A successful fill renames `registry.terraform.io/hashicorp/null/3.3.2/linux_arm64` into the shared directory. A lock-less `-plugin-dir` init then passes offline. A second fill keeps the existing entry and leaves no staging directory.
- The rename is safe:
  - `mv -T` onto an existing non-empty directory fails, so an entry is never replaced.
  - `mkdir -p` creates only the parent directory, never the platform directory, so a concurrent run cannot leave an empty target behind.
  - Staging sits beside the shared directory, so the rename stays on one filesystem.
  - The networked init has checked each download against the registry's checksums before the script moves it.
- After a fill, the worktree has a lock file written by the networked init. The second `-plugin-dir` init checks the shared entry against that lock.
- The p1 failure no longer applies. The shared directory is new, so the old `~/.terraform.d/plugin-cache` entries do not matter. The only bytes that reach it are whole platform directories from a successful init.
- Problems, Goals and Outcomes still match the prose. O1's checks now name the staged fill. R3 says that a bad entry written by hand stays red until it is removed by hand, which fits the stated design.

## Findings

- p1: resolved. R5 and spike 5 cover the lock-less case through staged fills and whole-directory renames, and the plan's Intent now explains why.

## Notes

The real-terraform test will need to point the script at a temporary plugin directory, for example through `XDG_CACHE_HOME`. That is a building detail, not a plan risk.
