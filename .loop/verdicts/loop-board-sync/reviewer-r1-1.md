---
type: verdict
title: 'Verdict: loop-board-sync reviewer round 1'
description: 'reviewer verdict for round 1 of loop-board-sync: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-27T06:27:08+00:00'
slug: loop-board-sync
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. The requests match GitHub's documentation and live schema, the ownership check holds against strangers, and each token stays on its own side. One stated reason is false, and two rare cases on the board and the links could make runs repeat writes or stop. None needs a second look.

## Checked

- Gates: `gate_stamp` is green on fingerprint 31064261e26f: pre_commit, cli_tests and r1 to r17. The briefing held no checklist lines.
- r1 to r17: I read each test against its `fails_when`. Each asserts the broken behavior on the fake's state or its recorded writes. None is skipped or mocks out the script.
- Real data: I ran the script against the fake GitHub with the tickets and plans of `origin/loop-state`. 166 tickets gave 15 open issues and 69 writes, and the second run gave 0 writes. All plan descriptions parse. No dependency of an open ticket is missing. At one write a second the first run fits the 15 minute limit.
- r18 (judgment): holds. The page names a classic token with only `project`, the secret `LOOP_BOARD_TOKEN`, the manual start, and grouping by Horizon under Column by. I read it and did not follow the steps on GitHub.
- r19 (judgment): holds. In GitHub's published REST data for version 2022-11-28, blocked_by has GET, POST with integer body `issue_id`, and DELETE with `issue_id` in the path. The script sends the issue's database `id`, not its number. The documented permission is Issues write. `state_reason` takes completed and not_planned. By live introspection, `ProjectV2FieldValue` has text, number (Float) and singleSelectOptionId (String). The inputs and payload fields of all four mutations, the option colors and the field types exist as used. The project queries need the project scope. I could not run them live, since my token lacks that scope. Spike 2 showed that the project-only token can add this repository's issue to the board.
- Strangers: the marker counts only at the start of a body whose author is `github-actions[bot]`. The other workflow that can write issues, claude-ollama, runs only for the operator. Issues opened with GITHUB_TOKEN start no workflow.
- Tokens: checkouts do not keep credentials, and only the sync step sees the board token.
- Failed runs: writes are per ticket and derived again from the current state, so a rerun continues. Two runs cannot overlap.
- Stages: the script's list covers every stage in `loopctl schema ticket`.

## Findings

- f1: the reason is given in `.github/workflows/loop-board-sync.yaml:5` and in ADR 0073. GitHub's docs say: "With the exception of GITHUB_TOKEN, secrets are not passed to the runner when a workflow is triggered from a forked repository." Keep the rule and correct the reason before the record is accepted.
- f2: the default is from live introspection, and the docs say adding an existing item returns its id. I did not test whether GitHub refuses field writes on an archived item. Asking for both archived states and skipping archived items, or a line in the reference page, would settle it.
- f3: the order of calls is plain from the code. I found no GitHub documentation on circular links, so the refusal is unconfirmed. The fix is cheap: one pass of removals, then one of adds.

## Notes

- GitHub documents `state_reason` as ignored unless `state` changes. An issue closed by hand as completed, whose ticket is dropped before the next run, may keep the wrong reason and get one useless write an hour.
- Until the secret is set, a run writes the public issues first and then fails at the board. Setting the secret before the merge avoids failed runs.
- A project that already has a field named Priority of another type makes the run fail with a GraphQL error.
