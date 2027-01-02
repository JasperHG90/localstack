---
type: verdict
title: 'Verdict: hermes-hands-code-to-ship plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-hands-code-to-ship: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T19:45:02+00:00'
slug: hermes-hands-code-to-ship
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The rewritten plan works as written. The queue, the look each minute and the table `ships` carry a hand-over from either process, and a number below zero breaks nothing outside the places the plan already changes. I found no unlisted risk that would break it. Round 1 had no findings to carry over.

## Checked

By reading code at origin/main, the spike's output and the Hermes 1.1.2 source. I ran no tests and no new spike.

- **R1.** The evidence answers it. `_set_session_context` binds only the source, so the platform is set to an empty string, and a bound value wins over the environment. A desktop session's source is `desktop`. Both processes have HERMES_HOME=/opt/data, and `execute` opens its database there.
- **Start from the desktop app.** `look()` takes every row that is `queued`, whoever wrote it, and only the gateway runs it. The tool needs no start of its own.
- **A number below zero.** It is a plain integer in the key (repo, issue), in `current_run`, `start`, `remember`, `finish`, `ended`, `follow` and `look`. It shows in the branch and folder (`queue`), the branch, `Closes #N` and message (`open_pull_request`), the hint in `done`, the messages of `finish` and `start_or_tell`, and the route's prompt. No GitHub call uses it: after the pull request opens, they all use `pr`. The `github-ship` route has no filter on it.
- **The label route on the same issue.** Both ways in share one row, and `build` changes only a row that is `over`. So a second way in is refused, and an ended issue can start again.
- **Who may call it.** The rule of `ask_analyst` fits Telegram. In the profiles `triage` and `ship`, and in webhook runs, the plugin's own guards refuse a tool that is not listed.
- **Push proxy.** It takes the owner's public repositories only, and `hermes/task-N` is under the allowed `hermes/`.
- **ADRs 0085 and 0088.** The plan names the two rules that it replaces, for these runs only.
- **Facts.** Problem, goal and outcome match the prose, and one outcome is right.

## Findings

None.

## Notes

For the build:

- Put the insert in one function that `build` and the tool share, with the same `WHERE ships.state = 'over'` and the same resets. Pick the next task number inside that one statement or transaction: two processes can write at once, and `deciding` locks only one of them.
- The repository comes from the model. Check its shape before it goes into a URL, refuse other owners and private ones in the tool, and keep the `full_name` that GitHub returns. The key is case-sensitive, so another spelling would give the issue a second row.
- Check that the number is an open issue. GitHub's issues endpoint also answers for a pull request.
- `mac_tools_guard` searches the whole text of a `tool_call`. From the desktop app, a task that names `ask_analyst`, `session_search` or `mcp__mac__` is refused with a message about something else, and `market_add_file` is refused everywhere. Tasks on this repository can name these. Match the called tool's name for the new rule, and test a task with such a word from both chats.
- The route's prompt says `Work on issue {issue.number}`. Give it a field for both cases, and keep `issue 7` for the label route, which a test asks for. A body that is queued during the deploy lacks a new field, and Hermes then prints the placeholder.
- A desktop chat that continues a Telegram chat can keep the source `telegram` with no platform, and is then refused. That is safe, but the message should say what to do.
- The draft record should also say that the main agent, which holds private context, reads a stranger's issue and writes a task nobody approves.
- The touches leave out the decision record, `cli/tests/test_mac_tools.py` and `cli/tests/test_hermes_github_ship.py`. With one outcome this changes no split.
- After the deploy, do one hand-over from the desktop app, as the spike asks.
