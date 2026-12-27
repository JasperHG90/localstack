---
type: eval
title: 'Eval: loop-board-sync'
description: 'Definition of done for loop-board-sync: 19 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T06:05:14+00:00'
slug: loop-board-sync
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 88bf8359a61b695ba8b2968608d296cb363d2010c7382cb271c297690d3974f0
  at: '2026-12-27T06:05:14+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the first sync opens exactly one issue for each open ticket, where open means stage is not done and dropped is false
  Fails when: with fixture ticket records in the ledger's shape (a stub, a planning ticket, a done ticket, and dropped tickets whose stage still reads stub and building) and no issues on the fake GitHub, the issues created are not exactly one for the stub and one for the planning ticket; the builder writes test_first_sync_opens_issues_only_for_open_tickets
- r2: a ticket's issue has the slug as title and a body with the plan's one-sentence description and a link to the plan, without the plan's text
  Fails when: the title is not exactly the slug, the body lacks the description from the plan's front matter or a link ending in blob/loop-state/.loop/plans/SLUG/README.md, or the body contains a marker sentence the fixture puts in the plan's Intent section; the builder writes test_issue_carries_slug_description_and_plan_link_only
- r3: a second sync of an unchanged ledger writes nothing to GitHub
  Fails when: after a first sync that made issues, a blocked-by link, board items and field values, the second sync sends the fake GitHub one or more writes (a REST POST, PATCH, PUT or DELETE, or a GraphQL mutation); the builder writes test_second_sync_writes_nothing
- r4: the sync finds a ticket's existing issue when GitHub returns it on a later page of the issue list
  Fails when: with the ticket's own issue only on the second page of the fake's issue list, the sync creates a second issue for that ticket; the builder writes test_issue_on_a_later_page_is_not_duplicated
- r5: an open issue closes as completed when its ticket is done and as not planned when its ticket is dropped
  Fails when: after the ticket turns done its issue is not closed with state_reason completed, or after a ticket gets dropped true while its stage still reads planning its issue is not closed with state_reason not_planned; the builder writes test_issue_closes_with_its_ticket
- r6: depends_on between two open tickets is a GitHub blocked-by link on the dependent ticket's issue, and the link goes when the dependency leaves the ledger
  Fails when: a ticket that depends on an open ticket and on a done ticket does not end with exactly one blocked-by link, to the open ticket's issue, or that link is still there after a sync in which depends_on no longer names the ticket; the builder writes test_blocked_by_links_match_open_dependencies
- r7: the sync touches only issues that its bot account opened and that carry its marker
  Fails when: the sync edits, closes, links or adds to the board an issue another account opened with a copied marker for an open, a done or a dropped ticket, or an issue the bot opened without the marker, or it opens no issue of its own for the open ticket whose marker was copied; the builder writes test_issues_the_sync_does_not_own_are_left_alone
- r8: the sync puts back a synced issue and board item that someone changed by hand on GitHub
  Fails when: after a hand edit of an open ticket's issue title and body, a hand close of its issue, and a hand change of its Stage value, the next sync does not restore the title, body, open state and Stage on the same issue, or opens a second issue; the builder writes test_hand_edits_on_github_are_overwritten
- r9: each open ticket's board item has Horizon Now past stub, Later for a stub with an open blocker, and Next for any other stub
  Fails when: Horizon is not Now for a planning ticket that has an open blocker, Later for a stub that depends on an open ticket, Next for a stub with no dependencies, Next for a stub whose only dependency is done, or Next for a stub whose only dependency is dropped with stage stub; the builder writes test_horizon_follows_stage_and_open_blockers
- r10: each open ticket's board item shows the Stage, Epic and Priority of its ticket record
  Fails when: for a ticket with stage planning, epic demo-epic and priority 1 the item's Stage, Epic and Priority are not planning, demo-epic and 1, or for a ticket with null epic and priority either field is not empty; the builder writes test_board_fields_match_the_ticket_record
- r11: the sync fills a new board item's fields in the same run, although GitHub does not list the item yet
  Fails when: with a fake board that leaves items added during the run out of its item list, a new ticket's item ends the run without its Stage or Horizon, or is added twice; the builder writes test_new_item_fields_are_set_before_the_board_lists_it
- r12: a board item that is not a loop ticket, such as issue #16, stays as it is
  Fails when: a fixture board item for an issue without the sync's marker is removed, archived or has a field value written by the sync; the builder writes test_foreign_board_items_are_left_alone
- r13: the sync writes issues and links with GITHUB_TOKEN and reaches the board with LOOP_BOARD_TOKEN
  Fails when: given two different fake tokens, any issue or blocked-by write carries the LOOP_BOARD_TOKEN value, or any project query or mutation carries the GITHUB_TOKEN value; the builder writes test_each_token_is_used_only_for_its_own_side
- r14: the workflow runs only every hour and by hand
  Fails when: the triggers of .github/workflows/loop-board-sync.yaml are not exactly schedule and workflow_dispatch, or the schedule is not one cron entry with a single fixed minute and * in the other four fields; the builder writes test_workflow_runs_hourly_and_by_hand_only
- r15: the workflow's GITHUB_TOKEN can write issues and nothing else, so the sync cannot push to loop-state
  Fails when: the permissions in force for the sync job (the job's own block, or the workflow's when the job has none) are not exactly contents: read and issues: write; the builder writes test_workflow_permissions_are_minimal
- r16: the workflow checks out loop-state and runs the sync script with both tokens, and only that step sees the board token
  Fails when: no checkout step has ref loop-state, no step runs scripts/loop_board_sync.py, that step's env lacks GITHUB_TOKEN or LOOP_BOARD_TOKEN, or secrets.LOOP_BOARD_TOKEN appears anywhere else in the workflow; the builder writes test_workflow_runs_the_script_on_loop_state
- r17: the how-to page docs/how-to/set-up-the-loop-board.md exists and follows the how-to skeleton
  Fails when: the page is missing, so the existing skeleton test has no case for it, or skeleton_errors returns an error for it
- r18 (judgment): an operator can set the board up from the how-to page alone
  Fails when: docs/how-to/set-up-the-loop-board.md does not say to make a classic token with only the project scope, to store it as the repository secret LOOP_BOARD_TOKEN, to start the workflow by hand, or how the board comes to be grouped by Horizon
- r19 (judgment): the requests the script sends are ones GitHub's API documents, since the fake GitHub in the tests cannot show that
  Fails when: a reviewer who compares the script with GitHub's REST and GraphQL documentation finds a path, method, id type, mutation or field value the documentation does not give, in particular for the blocked-by link and the project field values, or a documented permission beyond issues: write on GITHUB_TOKEN or the project scope on LOOP_BOARD_TOKEN. This is checked before the merge by reading; the live run against the real board is a separate check after the merge and is not part of this row
