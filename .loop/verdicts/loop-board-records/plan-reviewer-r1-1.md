---
type: verdict
title: 'Verdict: loop-board-records plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of loop-board-records: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-27T18:21:36+00:00'
slug: loop-board-records
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, and the listed risk is settled by the spike. GitHub's write limits do not break the backfill. Three premises need a revision: the plan contradicts accepted ADR 0073, writes to archived cards are untested and can stall the sync, and O2's kind and needs do not match what it does.

## Checked

- Spike loop-board-records/1: read its README, output, run.json, scripts and prototype. I also rendered the bodies again from the ledger copy it used. All 171 render, the longest is far below the limit, and no live @ mention is left. The evidence answers the listed risk.
- Backfill size: 155 tickets are closed. Creating, closing, adding a card and setting fields for all of them takes about 691 writes, so about 230 for a run of 50. At one second of pause plus an assumed 0.5 to 1.5 seconds of latency that is 6 to 10 minutes, inside the 15-minute job. About 100 of those writes a run are issue writes, which is below GitHub's documented 80 a minute and 500 an hour for creating content, even if three runs are started in one hour.
- Interrupted run: the marker finds issues already opened, an issue left open between create and close is closed by the next run, and missing cards are added then. The workflow's concurrency group stops two runs from overlapping.
- The live GraphQL schema has `archivedStates` with ARCHIVED and NOT_ARCHIVED, and defaults to NOT_ARCHIVED, as the plan assumes.
- Read ADR 0073, the workflow, the how-to and reference pages on origin/main, and the plan of loop-board-sync-reviewer-f2.
- Nothing was written to GitHub. No write to an archived card was tried.

## Findings

- p1: ADR 0073 says the workflow copies the open tickets, and that an issue MUST NOT hold the plan's text, only its description and a link. Listing reviews, judgements and spike questions for all tickets breaks both. The operator's words ask for the change, so the plan is not invalid, but the record must be superseded. Name the superseding record in the plan and in the touches of O1 and O2. The operator accepts it. Carry over the rules that still hold (no writes to loop-state, only bot-owned issues, token scope, no pull_request trigger), and state what an issue may hold now, including that it prints no signing account.
- p2: The plan expects the operator to archive cards. The prototype lists archived cards, which stops the hourly rewrite, but `sync_board` still calls `set_values` on them. A ticket whose card is archived and whose stage, epic or priority then changes gets a write. f2 itself warned that GitHub may refuse writes to an archived item, and then `_query` exits, so every run fails there. The patch kept in the f2 plan read `isArchived` and tested that an archived card stays as it is. This plan drops that without saying so. Either leave archived cards alone, which needs no spike, or run a spike on a scratch project: does `updateProjectV2ItemFieldValue` succeed on an archived item? The plan should say which behaviour it chose.
- p3: O2 gives every ticket an issue and card, which the operator sees and which fixes P2 on its own. It does not wait for O1: the current body, with a fallback for the one ticket without a plan, would do. Doing O1 first only saves rewriting the bodies. Mark O2 as a behaviour with `needs: none`, or say in the prose why it cannot ship alone. plan.split then judges the right facts. If it asks for a split, the operator can still choose to keep the ticket whole.

## Notes

- Not a finding: the sparse checkout must also fetch the events, evals, verdicts, spikes, reflections and archive folders. O1 already lists the workflow.
- Not a finding: loop-board-sync-reviewer-f2 stays a stub on the ledger, so drop it when this lands. Its sibling f3 (reversed dependencies) is not covered here.
