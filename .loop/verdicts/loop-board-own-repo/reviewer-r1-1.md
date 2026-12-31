---
type: verdict
title: 'Verdict: loop-board-own-repo reviewer round 1'
description: 'reviewer verdict for round 1 of loop-board-own-repo: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T11:52:07+00:00'
slug: loop-board-own-repo
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. The caller runs the public workflow at a pinned commit, for the same board, with the same permissions and one secret. Nothing localstack relied on is lost. Two documentation fixes remain, and neither needs a second review. The live dispatched run of O1 is still outstanding, so the called workflow has not yet been shown to run from here.

## Checked

- **Stamp:** I did not rerun the full gates. The existing stamp b32acdab (11:50 UTC, after the last file edit) is green for pre_commit, cli_tests and r1 to r7. I ran the caller tests and the how-to skeleton test myself (73 passed), and `kmctl check` (all checks passed).
- **r1 to r3:** I read the tests and broke a scratch copy of the workflow seven ways: a tag instead of a SHA, an extra permission, `secrets: inherit`, a `pull_request` trigger, the reserved concurrency group, another project title, and a cron that is not hourly. Each made the matching test fail.
- **r4:** GitHub serves `sync.yaml` and the script at f9f484f without a login, byte for byte the same as the local checkout.
- **r5 to r7:** Read against the tree. The old script path remains only in ADR 0073 and 0074.
- **Nothing lost:** I diffed the old script and tests against the pinned ones. Beyond formatting, the differences are `<` escaping, link removals before additions, and the board opened before any issue is written. The default title resolves to `localstack loop`. The time limit, sparse checkout and run-one-at-a-time rule moved to the called workflow. The 56 tests there pass.
- **Own checkout:** GitHub's contexts reference documents `job.workflow_repository` and `job.workflow_sha` for this use.
- **Docs:** The reference page and how-to match the pinned script on the views, the cap of 50, the 15 minutes, the horizons, archived cards and the log line.
- **ADR 0084:** loop-engineering-harness is private, toiminnot is public and holds general CI actions, and loop-board runs its tests in its own CI.
- **Stubs:** The pinned code fixes what `loop-board-sync-reviewer-f3` and `loop-board-records-reviewer-f3` describe.

## Findings

- **f1:** ADR 0073 and ADR 0074 list `scripts/loop_board_sync.py` as a source. `.claude/rules/okf-bundle.md` says a stale path in an accepted record gets a dated line under `## Corrections` that names the new value. Add one to each record, pointing to `loop_board_sync.py` in JasperHG90/loop-board. Row r7 already allows for such a line.
- **f2:** `gh api repos/JasperHG90/loop-board/git/refs` lists only `refs/heads/main`. The README there tells callers to use `@v1`, and the how-to here now links to those steps. Reuse by a second repository is the point of P1. The fix is in the other repository: push the tag.

## Notes

Do the dispatched run from the land/ branch before the merge, as planned. It is the only proof that the called workflow checks out its own commit.
