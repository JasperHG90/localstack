---
type: verdict
title: 'Verdict: hermes-hands-code-to-ship plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-hands-code-to-ship: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T19:00:16+00:00'
slug: hermes-hands-code-to-ship
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works as written. The plan's claims about the code hold, and I found no unlisted risk that would break it. The notes are for the build.

## Checked

By reading code, spike records and Hermes's source in a scratch copy from an earlier spike. I ran no tests, gates or new spike.

- **No triage starts.** `hermes.yaml` runs on `issues: labeled` only. `hermes-event.yaml` needs the label `Hermes` and the repository's owner as actor, and the route filters on action, label and sender again. An unlabeled issue that the App opens passes none of these.
- **The buttons carry the whole text.** `tell_operator` splits a long text over messages, sends it without a parse mode and puts the buttons under the last piece. The button holds only the id. `hand_in` deletes the draft when Telegram refuses a piece. The webhook template keeps a text field whole, so the run gets the full task.
- **Only the operator's tap counts.** spike:hermes-sends-mail/1 and spike:hermes-plan-buttons/1 show it on Hermes 1.1.2, and `pressed` checks the person and the chat again.
- **The guard's rule fits.** `ask_analyst` already uses it: `turn_problem()`, not cron, platform Telegram, and a match inside `tool_call`. Email, A2A, webhook, jobs and Desktop come out as strangers. In the profiles `triage` and `ship` the plugin's own guards allow listed tools only, so a new name is refused there.
- **The main agent gets the tool.** Hermes turns a plugin's toolset on for a platform unless `known_plugin_toolsets` names it, and Telegram has no entry there.
- **`ships` rows.** The key is (repo, issue), and a new issue has a new number, so it meets no old row. Branch, `Closes #N` and the follow-up derive from that row.
- **GitHub rights.** The component page says that the App may write issues.
- **Facts.** Problem, goal and outcomes match the prose. O2 cannot ship alone, and O1 waits on it.

## Findings

None.

## Notes

- `build()` calls `post()`, which comments on an existing issue, and `drafts.issue` is NOT NULL. The new path must open the issue instead of calling it. `CREATE TABLE IF NOT EXISTS` adds no column to the live database, so use a new table or a migration.
- The repository now comes from the model, not from a signed event. Check its shape before it goes into a GitHub URL, keep the `full_name` that GitHub returns (the `ships` key is case-sensitive), and refuse other owners at once: the push proxy takes only the operator's repositories.
- ADR 0085 says that the repository and issue must come from the signed event, never from the model. That is about webhook runs, but this is a new way in, so record it in a dated correction or a draft record.
- `mac_tools_guard` searches all arguments of a `tool_call`. A task whose text names `market_add_file` is refused, also for the operator.
- When a build ends without a pull request, `finish` tells the operator to remove the label `Hermes` and add it again. A handed issue has no label, so that message needs other words.
- Check the title for characters that do not show too. `problem()` is called on the text only.
- The touches leave out `cli/tests/test_mac_tools.py`, where the guard's tests are, and `github_triage.yaml`, which lists the plugin's tools.
- `ship-runs-the-loop` and `ship-has-kmctl-and-gate-tools` change `github_ship.py` and SOUL.md too. If this ticket lands first, work in a public repository with the loop goes to ship before ship has the loop's gates.
