---
type: eval
title: 'Eval: loop-board-from-code'
description: 'Definition of done for loop-board-from-code: 10 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-27T09:55:39+00:00'
slug: loop-board-from-code
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 6dffd2b792a34f4498168561f3bfc0439605efa468df06aee9e72a9460aff366
  at: '2026-12-27T09:55:39+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: when the token's owner has no open project with the wanted title, the sync creates one with that title and the fields Stage, Epic, Priority and Horizon
  Fails when: with no project on the fake GitHub, or with only a closed project of that title and an open project whose title merely contains it, one sync does not end with exactly one new open project of exactly that title holding all four fields and the open ticket's item, or it changes either of the other projects; the builder writes test_a_missing_project_is_created_by_title
- r2: the sync gives a new project a Kanban view with the Stage options as columns and a Roadmap view with the Horizon options as columns
  Fails when: after one sync that starts without a project, the project does not have exactly one view named Kanban with the board layout and Stage as its column field, and exactly one view named Roadmap with the board layout and Horizon as its column field; the fake gives a view made without a column field the built-in Status field; the builder writes test_a_new_project_gets_both_board_views
- r3: a Kanban or Roadmap view that someone changed is replaced by one with the right layout and columns
  Fails when: for either name, starting from a view with the board layout and the wrong column field, or from a view with the table layout, one sync does not end with exactly one view of that name, with the board layout and the right column field (Stage for Kanban, Horizon for Roadmap); the builder writes test_a_changed_view_is_replaced, covering both names and both kinds of change
- r4: the sync creates the replacement view before it deletes the old one, so a failed create loses no view
  Fails when: the fake GitHub records the delete of a changed Kanban view before the create of its replacement, or, when the fake refuses the create, the sync does not stop with an error or the old view is gone; the builder writes test_a_view_is_deleted_only_after_its_replacement_exists
- r5: views with other names stay as they are while the sync replaces a changed view
  Fails when: in a sync that replaces a changed Kanban view, a table view named View 1 or a board view named Mine with Horizon as its columns is deleted, created again or changed; the builder writes test_views_with_other_names_are_left_alone, which also asserts that the Kanban view was replaced
- r6: a second sync after one that built the project from nothing writes nothing
  Fails when: after a first sync that created the project, its fields, both views and an item, the second sync sends one or more writes (a REST POST, PATCH, PUT or DELETE, or a GraphQL mutation), or the fake has more than one project; the builder writes test_second_sync_after_building_the_project_writes_nothing
- r7: the sync creates views at /users/LOGIN/projectsV2/NUMBER/views, with the owner's login name and the number of the project it found or created
  Fails when: with a fake owner whose login and numeric id differ, and which answers 404 to the numeric id as GitHub does, no view is created, or any view call has a path other than /users/LOGIN/projectsV2/NUMBER/views with that login and that project's number; the builder writes test_views_are_created_under_the_owners_login
- r8: project and view calls carry only LOOP_BOARD_TOKEN, and issue calls carry only GITHUB_TOKEN
  Fails when: given two different fake tokens and a sync that builds the project from nothing, no REST view call is made, any GraphQL or /users/ call carries the GITHUB_TOKEN value, or any /repos/ call carries the LOOP_BOARD_TOKEN value; the builder writes test_view_calls_carry_only_the_board_token
- r9: the workflow names the board by the title of the existing board, localstack loop, so the first run finds it instead of making a second one
  Fails when: the step that runs scripts/loop_board_sync.py does not pass --project with the value localstack loop as one shell argument, as with the number 3 today; the builder writes test_workflow_names_the_board_by_title
- r10 (judgment): an operator can set up or rebuild the board from docs/how-to/set-up-the-loop-board.md without a click in the project
  Fails when: the page still asks for an existing project, tells the reader to change a layout, column or view in the project, or does not say that running the workflow rebuilds a lost board; or docs/how-to/set-up-the-loop-board.md or docs/reference/github-actions.md does not match what the sync does with a missing project, a changed Kanban or Roadmap view, and views with other names. Creating the token on GitHub's token page is allowed
