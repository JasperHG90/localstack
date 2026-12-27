---
type: eval
title: 'Eval: loop-board-records'
description: 'Definition of done for loop-board-records: 13 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-27T18:25:01+00:00'
slug: loop-board-records
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 31491170a8e80aa30c21e914b925596f43f9b741f0bd530148f2617f30674d3b
  at: '2026-12-27T18:25:01+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: a closed ticket's issue says how it ended: its pull request, else its landing commit, or why it was dropped
  Fails when: after one sync of three tickets, the body of the done ticket whose land event has a pr lacks that pull request's URL, or the body of the done ticket whose land event has a sha and no pr lacks a link to https://github.com/REPO/commit/SHA with that sha, or the body of the dropped ticket lacks the reason in its drop event; the builder writes test_an_issue_says_how_its_ticket_ended
- r2: an issue lists its ticket's plan, eval, reviews, spikes, judgements and reflection from the loose files on the ledger
  Fails when: for a ticket with loose files of each kind, the body lacks a link to blob/loop-state/ for the plan README, the eval README, the reflection, a spike's README or a review's Markdown verdict; or lacks, for a plan review and for two code review rounds with different verdicts, a line with that review's pass name, round number and verdict; or lacks a spike's question on the line with its number; or lacks a judgement's point and acted_answer on one line, for one judgement the service answered and one with answer null that took its fallback; the builder writes test_an_issue_lists_each_kind_of_record
- r3: an issue lists the judgement that routed the operator's ask, which loopctl keeps in .loop/events/untracked/judgements.jsonl and ties to the ticket with a judgement-link event
  Fails when: with two ask.route judgements of different acted_answer in the untracked log and a judgement-link event tying each to a different ticket, a ticket's body lacks ask.route with its own judgement's acted_answer on one line, or shows the other ticket's; the builder writes test_an_issue_lists_the_judgement_that_routed_its_ask
- r4: a packed ticket's issue still lists its reviews and spikes, links its archive, and links no file that is gone
  Fails when: for a done ticket whose verdict, spike and eval files exist only inside .loop/archive/SLUG.tar.gz, while its plan and event logs are loose, the body lacks a review's pass name, round and verdict, or a spike's number and question, or a link to blob/loop-state/.loop/archive/SLUG.tar.gz, or holds any blob/loop-state/ link whose path does not exist in the fixture ledger; the builder writes test_a_packed_ticket_lists_its_records_without_dead_links
- r5: a ticket without a plan gets an issue and does not stop the run
  Fails when: with a done ticket that has no .loop/plans/SLUG folder and no event logs, and an open ticket that sorts after it, the sync raises, or either ticket has no issue or no card afterwards, or the first one's body links a plan; the builder writes test_a_ticket_without_a_plan_does_not_stop_the_sync
- r6: an issue shows no account that signed, granted or ran a step
  Fails when: with the invented account signer-acct@example.com as the signer in the ticket record's signoff and in the signoff and transition events, and as by in the grant, drop, done, waive and judgement-label events, the text signer-acct appears in any issue title or body the sync sends, or the dropped ticket's body lacks its drop reason (which shows the events were read); the builder writes test_an_issue_names_no_signer_or_grantor
- r7: an @ mention in any listed record notifies nobody on GitHub
  Fails when: with @octocat in a ticket's plan description, drop reason and spike question, the body holds the text @octocat, or does not hold octocat three times (once for each record); the builder writes test_a_record_cannot_mention_a_github_user
- r8: a ticket that was done or dropped before it had an issue gets a closed issue and a card
  Fails when: after one sync against a GitHub with no issues, a done ticket does not have exactly one issue with state closed and state_reason completed and one card with Stage done, or a ticket dropped in stage building does not have exactly one issue with state closed and state_reason not_planned and one card with Stage dropped; the builder writes test_closed_tickets_get_a_closed_issue_and_a_card, which replaces test_first_sync_opens_issues_only_for_open_tickets
- r9: one run opens at most 50 issues for closed tickets, and the next run opens the rest
  Fails when: with 60 closed tickets and 2 open ones that sort after them, the first sync does not leave exactly 50 closed-ticket issues plus both open tickets' issues, or the second does not leave exactly one issue and one card for each of the 62 tickets, with all 60 closed tickets' issues closed, or a third sync writes anything; the builder writes test_closed_tickets_past_the_cap_wait_for_the_next_run
- r10: a second sync of an unchanged ledger with every kind of record writes nothing
  Fails when: after a first sync of a ledger holding an open ticket with loose records, a done packed ticket and a dropped ticket, which must leave three issues, the second sync sends one or more writes (a REST POST, PATCH, PUT or DELETE, or a GraphQL mutation); the builder writes test_second_sync_of_a_full_record_writes_nothing
- r11: the sync does not add or write a card that the operator archived
  Fails when: with a fake GitHub that lists an archived card only when the items query asks for archivedStates with ARCHIVED, as GitHub does, and with the cards of a done ticket and of an open stub archived after a first sync, a second sync writes anything, or a third sync after the stub moved to planning sends any project mutation; the builder writes test_an_archived_card_is_left_alone
- r12: the workflow checks out every loop-state folder the script reads
  Fails when: for a fixture ledger holding every kind of record r1 to r4 name, the issue bodies made from a copy with only the folders in the loop-state checkout's sparse-checkout list differ from those made from the whole ledger, or the whole ledger's bodies lack a link into any of .loop/plans, .loop/evals, .loop/verdicts, .loop/spikes, .loop/reflections or .loop/archive; the builder writes test_workflow_checks_out_every_folder_the_script_reads
- r13 (judgment): the docs describe the issues, cards and cap as the sync now makes them
  Fails when: docs/reference/github-actions.md still says a done or dropped ticket that never had an issue gets none, or does not name the records an issue lists, the cap of 50 closed tickets per run, or what happens to an archived card; or docs/how-to/set-up-the-loop-board.md still says the board shows only open tickets, misquotes the count the run's log ends with, or does not say that a new board takes more than one run to fill; or either page contradicts the script
