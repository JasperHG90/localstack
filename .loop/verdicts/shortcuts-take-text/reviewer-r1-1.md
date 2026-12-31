---
type: verdict
title: 'Verdict: shortcuts-take-text reviewer round 1'
description: 'reviewer verdict for round 1 of shortcuts-take-text: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T12:41:44+00:00'
slug: shortcuts-take-text
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says and nothing more. `shortcuts_run` asks for `public.plain-text`, and a program that ends without printing anything now yields an error that names the signal or status. No findings.

## Checked

- Gates: `gate_stamp shortcuts-take-text` is green on fingerprint 5f9e4144: pre_commit, cli_tests, r1 (1 test) and r2 (3 tests) passed.
- r1: the test reads the recorded run call and compares the value after `--output-type` exactly. In a scratch copy, putting `public.utf8-plain-text` back makes it fail.
- r2: the stand-in answers `list`, then kills itself with SIGBUS without printing. In a scratch copy, removing `ended(...)` makes the SIGBUS and `status 3` cases fail. The third case guards that printed words still get through, and passes either way by design.
- r3 (judgment): holds. Spike 2 calls `shortcuts_run` over MCP on the installed app with two non-empty invented texts. Neither call errors and both outputs equal the input. The installed server's hash, 40251e95ad491b6e, equals the hash of this ticket's `server.py` merged with 6127e7297, which I computed myself. So the record is of this ticket's code.
- Code: `server.py` 957-998 read in context. `subprocess` starts the program directly, so a signal arrives as a negative return code. The timeout path is unchanged.
- Landing: both changed files merge with 6127e7297 without conflict.
- Consistency: `.okf/components/hermes.md`, ADR 0082, the how-to, SOUL.md and `mac_tools_guard.py` say nothing the change makes false.

## Findings

None.

## Notes

- `test_a_hung_speech_to_text_ends_and_leaves_no_speech_behind` failed once in 7 runs of the merged test file, and passed in 8 runs of it alone without this ticket. It reads the child's `/proc` state directly after SIGKILL and saw `R` instead of `Z`, so it looks like a race. It is in main already and this ticket does not touch it. A short wait before the assertion would likely fix it, in its own change.
- No test asserts the added sentence "It may have done its work, so ask the operator before you run it again". No eval row asks for one.
