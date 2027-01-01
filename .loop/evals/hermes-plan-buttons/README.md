---
type: eval
title: 'Eval: hermes-plan-buttons'
description: 'Definition of done for hermes-plan-buttons: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T14:04:15+00:00'
slug: hermes-plan-buttons
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 9cadef3f3fa8f795a7485c42ba45d86d8aa73663c27a46a25c6a6c3b17124ba7
  at: '2027-01-01T14:04:15+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: A plan on Telegram has the buttons `Build it`, `Only post it` and `Drop it` under its last message, and each button carries the draft's id.
  Fails when: The new test hands in a plan that takes more than one message and one that takes a single message. It fails when the last message's inline keyboard does not have exactly the three texts `Build it`, `Only post it` and `Drop it`, when an earlier message has a `reply_markup`, when a button's `callback_data` does not hold the draft's id or does not start with the name the plugin gave to `register_sdk_button` and a colon, or when a `callback_data` is over Telegram's 64 bytes.
- r2: A tap by the operator does once what its command does, also when taps come at the same time, and reports the result.
  Fails when: The new test, one case per button, passes the `callback_data` that was sent to the registered button handler in 8 taps at the same time and once more after. It fails when `Build it` does not give exactly one comment with the plan's text, the plan's labels and one start at the webhook; when `Only post it` does not give exactly one comment and the labels, or starts a build; when `Drop it` posts or starts anything, or `/triage approve ID` still posts the draft after it; when not exactly one Telegram message to the operator has the result (`Hermes builds octo/demo#7`, `Posted draft ID` with the issue's link, `Dropped draft ID`); when an answer to a tap is over Telegram's 200 characters; or when after `Build it` or `Drop it` no edit of the tapped message takes its buttons away.
- r3: A tap by another person or in another chat does nothing and shows nothing of the draft.
  Fails when: For each of the three buttons the new test taps as another person in their own chat, as another person in the operator's chat, without a person, and as the operator in a group. It fails when such a tap posts to GitHub, starts a build, changes the draft's state, sends a Telegram message or edits the buttons, when its answer holds the plan's text, `octo/demo` or the draft's id, or when the operator's own tap after them does not work.
- r4: The buttons of a plan that was sent before a restart of Hermes still work after it.
  Fails when: The new test sends a plan, loads the plugin again with the lab's `load()`, and passes the `callback_data` from the old message to the newly registered handler, one case per button on a fresh draft. It fails when `Build it` does not start exactly one build with the plan's text, when `Only post it` does not post exactly the plan's comment, or when `Drop it` does not set the draft to `dropped`.
- r5: When a tap could not finish, the operator gets a message that says so, and the buttons stay and still work.
  Fails when: The new test makes GitHub refuse the comment, for `Build it` and for `Only post it`. It fails when no Telegram message to the operator says that the draft was not fully posted, when the tapped message's buttons are taken away or a build starts, or when a second tap after GitHub works again does not post exactly one comment (and for `Build it` start exactly one build).
- r6: Commits made with the git settings of the sandbox's image have the GitHub App as author and committer.
  Fails when: The new test runs the git settings of `applications/hermes-runtime/start.sh` against a system git config of its own, and commits in a new repository with no other git identity. It fails when the commit's author or committer name is not `localstack-hermes[bot]`, when either email does not match `^[0-9]+\+localstack-hermes\[bot\]@users\.noreply\.github\.com$`, or when either sandbox job in `deployments/applications/services.tf` still has the version `0.1.4`, the image without this setting.
- r7: The how-to tells the operator to decide with the buttons, and keeps the commands as the fallback.
  Fails when: The new test reads `docs/how-to/hand-a-github-issue-to-hermes.md`. It fails when the page lacks one of `Build it`, `Only post it` and `Drop it`, lacks one of `/triage build`, `/triage approve` and `/triage drop`, or names a command in step 4 before the first button.
