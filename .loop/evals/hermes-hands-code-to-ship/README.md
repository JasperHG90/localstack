---
type: eval
title: 'Eval: hermes-hands-code-to-ship'
description: 'Definition of done for hermes-hands-code-to-ship: 14 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T19:00:47+00:00'
slug: hermes-hands-code-to-ship
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 5687f7c1a9fcb28f528d74dce28d24e933c0aef28d5d104e95c9dd05dacbe878
  at: '2027-01-02T19:00:47+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: A task from the chat changes nothing on GitHub and starts no run until the operator taps Build it.
  Fails when: After a call of hand_to_ship for a public repository in the operator's Telegram session, the made-up GitHub got any request other than GET or the made-up webhook got a start: right after the call, after a restart of the plugin and a look(), or after a tap on Build it by another user, in another chat or on another platform; or the operator's own tap after that opens no issue. The builder writes this test.
- r2: The operator reads the repository, the title and the whole text before deciding, also when the text needs more than one Telegram message.
  Fails when: For a short text with Markdown and for the text LONG, which needs more than one message, the joined messages lack the repository, the title, the whole text unchanged, or a statement that it becomes a public issue; or a message has a parse_mode, goes to another chat or is over 4096 UTF-16 units; or the buttons are not exactly Build it and Drop it, under the last message only. The builder writes this test, parametrized over the two texts.
- r3: Build it opens one issue with exactly the title and text that the operator was shown, and writes nothing else to GitHub.
  Fails when: After the operator's tap on Build it, for a short text with Markdown and for the text LONG, the requests to GitHub other than GET are not exactly one POST to /repos/octo/demo/issues whose body is exactly the keys title and body with the shown title and the shown text. A labels key, a label request or a comment fails it too. The builder writes this test and adds issues to the made-up GitHub.
- r4: Build it starts one run of ship for the new issue, with the text that the operator was shown.
  Fails when: After the operator's tap on Build it, for a short text and for the text LONG, the webhook did not get exactly one start; or its repository or issue number is not that of the issue GitHub just made, or its branch is not hermes/issue-N for that number; or its task does not begin with 'Build this plan. The operator approved it:', lacks the shown text unchanged, or holds other words than that sentence, the shown title and the shown text. The builder writes this test.
- r5: The operator gets the link of a pull request that closes the new issue.
  Fails when: After Build it on a task from the chat and a run that ends with github_ship_done, there is not exactly one pull request, its head is not hermes/issue-N or its text lacks 'Closes #N' for the number of the new issue, or no Telegram message to the operator has its link. The builder writes this test.
- r6: The tool refuses a private repository at once.
  Fails when: For a repository that the made-up GitHub calls private, the result of hand_to_ship has no error that contains 'private', or the operator gets any message, or GitHub gets any request other than GET. The builder writes this test.
- r7: The tool refuses a title or text with characters that do not show.
  Fails when: For U+202E, U+3164 or U+E0141, in the title or in the text, the result of hand_to_ship has no error that names the character, such as 'U+202E', or the operator gets any message; or the same call without the character is then refused. The builder writes this test, parametrized over title and text.
- r8: A second tap on Build it opens no second issue and starts no second run.
  Fails when: After eight taps on Build it at the same time, a restart of the plugin and one more tap with the same button data, GitHub did not get exactly one POST to /repos/octo/demo/issues, or the webhook did not get exactly one start. The builder writes this test.
- r9: When GitHub gave no good answer to the first tap, a second tap ends with exactly one issue that Hermes opened for the task.
  Fails when: The first tap gets HTTP 502 for the new issue, the plugin restarts, and a second tap follows with GitHub working. Then, in any of four cases, Hermes has not opened exactly one issue for this task, or the webhook did not get exactly one start, with that issue's number: GitHub took the issue before the 502 (the second tap must not POST again); GitHub did not take it; GitHub did not take it and a stranger has an issue with the same title and text; GitHub did not take it and Hermes has such an issue from before the task was made. The first tap starting a run fails it too. The builder writes this test, parametrized over the four cases.
- r10: Drop it ends the task for good.
  Fails when: After the operator's tap on Drop it, the buttons under the message are not removed or no message says that the task was dropped; or a later tap with the kept Build it data, also after a restart of the plugin, makes any request to GitHub other than GET or starts a run. The builder writes this test.
- r11: Only a turn that the operator's own Telegram message started may call hand_to_ship.
  Fails when: With platform telegram, no scheduled job and a typed message, the hook of mac_tools_guard does not return None for hand_to_ship in every form of shapes(). Or it does not answer action 'block' for hand_to_ship in any one form of shapes(), or for a tool_call list with terminal before hand_to_ship, in any of: telegram with each of the five states of AUTOMATIC; platform local, desktop, email, webhook, a2a, api_server, cli, discord, cron or the empty platform with a typed message; a scheduled job (HERMES_CRON_SESSION 1) on platform cron or telegram. The builder writes this test.
- r12: The profiles triage and ship cannot call hand_to_ship, and the main profile's Telegram chat can.
  Fails when: The plugin does not register a tool called hand_to_ship; or the plugin's own hooks do not block it, directly and in every form of shapes(), in a triage run, in a ship run, or in a telegram session of the operator in the profile triage or ship; or they block it in the operator's telegram session in the main profile. The builder writes this test.
- r13: SOUL.md tells the main agent when to use hand_to_ship and what to put in the text.
  Fails when: No single paragraph of deployments/applications/services/hermes/SOUL.md names `hand_to_ship` and says all four: it is for a code change in a public repository; the agent does not commit that change itself; ship knows nothing of the chat, so the text holds all that it needs; the issue is public, so the text holds nothing private. The builder writes this test, with a pattern for each of the four.
- r14 (judgment): The pages tell the operator how to hand over code from the chat, and no instruction contradicts it.
  Fails when: docs/how-to/hand-a-github-issue-to-hermes.md does not say that the operator can ask for a code change in the Telegram chat, that the shown title and text become a public issue, what Build it and Drop it do, and that a private repository is refused; or .okf/components/hermes.md does not describe hand_to_ship, who may call it and how a lost answer is handled; or a sentence in either page or in SOUL.md still says that a build starts only from the label, or tells the main agent to commit a change that SOUL.md now hands to ship.
