---
type: verdict
title: 'Verdict: hermes-shortcuts-memos-maps reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-shortcuts-memos-maps: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T01:10:28+00:00'
slug: hermes-shortcuts-memos-maps
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

One blocking finding. The approval gate itself holds: I found no way to run a shortcut without the question. But the question can be made to leave out the shortcut's name or part of its input, so a hostile mail that steers the model can get a tap for something the operator did not see. ADR 0082 makes showing both a MUST. The voice memo, maps, notes, `open` and Nomad changes are sound, apart from two small findings.

## Checked

- **Gates.** I ran `gate_stamp` again: green on fingerprint 0e124532, with pre_commit, cli_tests and r1 to r12 all exit 0. The server.py on the Mac has the same SHA-256 as the one in the worktree, and the running config has the `ask` rule.
- **Ways round the question** (Hermes 1.1.2 source). `approvals.tools` is applied to the final tool name and arguments in both dispatch paths, so `tool_call` and rewritten arguments reach it. `require_human` ignores mode off, yolo and the auto-approve callback of subagents. With nobody there it blocks. `mac_tools_guard` refuses cron and other platforms. A policy that cannot be read blocks.
- **What the question shows.** I ran Hermes's own `_display_invocation` and a server on mcp 2.3.0, the version in Hermes's lock file. This gave f1.
- **Option injection.** The command gets only an identifier of 36 hex digits or dashes from the folder list, and paths the server makes. The name and text never become arguments. A newline in a shortcut's own name could at most forge a list line, and only the operator makes those names.
- **ZPATH.** Only the last part of the path is used, under the Recordings folder, so it cannot leave it.
- **save_part.** I ran it with av 18.1.1 on an invented 100-second AAC file in parts of 30 seconds. Parts were 29.999, 29.999, 29.999 and 10.007 seconds, 100.004 in total: no gap or overlap that matters. A start past the end gives an empty part.
- **Swift wait loop.** It runs the main loop, stops after 25 seconds, and a late answer only sets a captured variable. Three slow waits pass the 60 seconds of `call`, which then says so.
- **Rows r1 to r12.** The tests assert their `fails_when`. r9 allows a stand-in for speech, and f3 is about what that leaves open.
- **r13 (judgment).** I read spike 4's script and output: 33 tools, four ways to travel with a time and both places, and the shortcuts exception named. Full Disk Access was given and the voice memo tools answered, on an empty library. It says plainly that the Telegram question and a real recording were not seen. That meets the row.
- **Texts.** ADR 0082, the correction in 0081, the user page, SOUL.md and the component page agree with the code, except for the MUST in f1. The button names and the five minutes match Hermes.

## Findings

**f1 (contract, blocking).** `_display_invocation` in Hermes's `approval/tool_policy.py` dumps the arguments with sorted keys and cuts at 600 characters. Two results, both reproduced:

- `{"aaa": "Turns on the lights. " * 40, "name": "Send to Ann", "text": "hi"}` shows only the filler and `… (888 chars)`. The name is not on the card. Hermes passes unknown arguments on, and the MCP server ignores them and runs the shortcut.
- A `text` of about 700 characters is shown without its end, so the harmful part can be placed there.

A fix has to make sure that everything that runs was on the card. For example: refuse a call with any argument but `name` and `text` (in `mac_tools_guard`, or with a strict argument model in the server, because the tool function never sees the extra ones), and refuse a `text` that does not fit in the 600 characters once written as JSON with the name. Add a test for each. Hermes also masks phone numbers in the card (`+316****5678`), which the ADR should say as a risk.

**f2 (bug, not blocking).** `speech` cleans its own folder, but `transcribe.py` makes a second one in the system's temporary folder, and SIGKILL gives it no chance to remove it. Starting it with `TMPDIR` set to the folder `speech` already removes is enough.

**f3 (test-strength, not blocking).** The hung-whisper path can be tested without `av`: replace `save_part`, point `TRANSCRIBE` at a script that starts a child and sleeps, and set `SPEECH_SECONDS` low. That test can also cover f2. For `save_part`, a stand-in `av` module that gives frames with times would pin the boundaries.

## Notes

- `.okf/components/hermes.md:277` says `timeouts.tools` is 600, while config.yaml has 960. This was wrong before this ticket.
- In the user page, the line in Step 7 that starts with "your events. Try" is far over 80 characters.
