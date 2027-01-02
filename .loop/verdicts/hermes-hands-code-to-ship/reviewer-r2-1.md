---
type: verdict
title: 'Verdict: hermes-hands-code-to-ship reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-hands-code-to-ship: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T20:16:08+00:00'
slug: hermes-hands-code-to-ship
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

The change does what the operator asked, and I found no defect in the code. The label route behaves as before. Two findings remain, and neither needs a second look: tests that assert less than their rows, and one stale line in a diagram.

## Checked

- **Gates.** I ran `gate_stamp`: green, pre_commit, cli_tests and r1 to r9 all exit 0. `kmctl check` passes.
- **Label route.** `enqueue` holds the same SQL as the old `build`. My own tests, in a copy of the tree: a label build that is queued, running or idle refuses `hand_to_ship` in both letter cases and no row changes. A chat run refuses `Build it` on the same issue. A closed pull request lets the issue be handed over again. The prompt still says `issue 7 of`. The one changed text is the message for a build that ended without a pull request, as the plan asks.
- **Two writers.** 24 hand-overs from 12 threads gave 24 rows with 24 numbers, and 24 for one issue gave one. That was threads with a connection for each call, not two processes. The upsert is one SQLite statement, and a taken number is tried again.
- **Numbers below zero.** Branch, prompt, pull request, Telegram messages, hint and result all show `task-N`. The sign shows only in the folder name and in one log line.
- **`hands_over`.** I compared it with `normalize_tool_call_entries` in the Hermes 1.1.2 source. It is true only for shapes in which Hermes runs `hand_to_ship` and nothing else. Mixed lists in both orders, lists as JSON text, `calls` beside `name`, extra keys, a null or dict `calls`, and names with spaces all stay blocked for four guarded tools. Shapes it does not know fall back to the text search.
- **Who may call it.** A desktop chat with every state of the turn is let in. An empty platform with the source empty, cli, cron or api_server is not, and neither is a mail turn.
- **Dashboard.** It is a task in the same Nomad group with the same env, so it reads the same token file and database. In 1.1.2 a plugin's toolset is on for a platform unless the config names it as known, so the main agent gets the tool.
- **r10, judged by reading: holds.** The how-to has both chats, both kinds of request, the start within a minute, nothing to approve, and only public repositories of the operator. The component page says what the tool does, who may call it, and that any desktop turn may. ADR 0096 is a draft, replaces the approval for these runs, names ADRs 0085 and 0088 and keeps the plan for labels. Both old records have dated corrections. No sentence in the pages or files that the row names says that only the label starts ship.
- **Repo rules.** No client data or private details in the diff. The how-to has the four sections.

## Findings

**f1** (test-mismatch, not blocking). I changed the code in a copy and ran the related tests. These changes passed unnoticed:

- r3: the follow-up of a task loses the link and the cause. The test checks only the branch.
- r4: the error does not say `private`, or does not name the hidden character. The test checks only that there is an error. It also has no U+E0141, and does not check that a bad name causes no request.
- r5: the row wants an issue that came through the label route. The test hands it over from the chat, so nothing tests the two ways in against each other.
- r6: a `tool_call` list with `terminal` before `hand_to_ship` from a mail turn is let in. Also untested are a desktop chat with the states of AUTOMATIC, and the sources cron and api_server.
- r8: the message lacks the repository's name or `#7`.
- `hands_over` in mac_tools_guard.py: without its check on extra keys, `{"name": "hand_to_ship", "calls": [{"name": "ask_analyst"}]}` passes the outer guard, because Hermes runs `calls`. Hermes runs the hook again for the inner tool, so this is the first of two locks. Add that shape to the test.

I ran most of these checks myself and the code is right, so plain extra assertions are enough. That is why this does not block.

**f2** (docs, not blocking). `.okf/architecture/cluster-c4/ai.drawio:28` says `Builds approved plans, away from the operator's files`. `Builds code` or `Builds plans and tasks` is true for both ways in.

## Notes

- A row that is `queued` while the deploy happens has a body without `work`, so its prompt would say `Work on {work} the public GitHub repository`. The run still has its branch and task. Deploy when nothing is queued.
- A task with a tab in it is refused with `U+0009`, for example a Makefile snippet. The model can write it again with spaces.
- The log line `The look at %s#%s failed` shows `#-1` for a task.
- ADR 0096 has a short broken line under `Risks we accept`, after `It can bend the task. An`.
- The hand-over from a real desktop chat is still to be confirmed after the deploy, as the spike says.
