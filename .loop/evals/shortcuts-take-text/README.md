---
type: eval
title: 'Eval: shortcuts-take-text'
description: 'Definition of done for shortcuts-take-text: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:47:42+00:00'
slug: shortcuts-take-text
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: f7937f30f793164d85025f4ba9bca92a26215e6f0d4fbd84d28eb7ce42599c5e
  at: '2026-12-31T11:47:42+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: shortcuts_run with text asks Apple's shortcuts program for its output as public.plain-text, the type that does not crash it.
  Fails when: In the new test test_a_shortcut_with_text_is_asked_for_plain_text, which calls shortcuts_run with text through the `shortcuts` fixture, the recorded run call has a value after --output-type other than exactly public.plain-text, or has no --output-type.
- r2: When the shortcuts program is killed by a signal and printed nothing, the error of shortcuts_run says which signal ended it.
  Fails when: In the new test test_a_shortcuts_program_that_dies_silently_says_how_it_ended, the stand-in answers `list`, then on `run` kills itself with SIGBUS and prints nothing, and the error of shortcuts_run names that signal neither by its name (SIGBUS) nor by its number on the machine that runs the test.
- r3 (judgment): On the Mac, the changed shortcuts_run runs the shortcut "Say on the Mac" with text and returns that text as its output.
  Fails when: No spike under .loop/spikes/shortcuts-take-text/ after spike 1 records a call of this ticket's shortcuts_run (not of Apple's program directly) on the Mac with a non-empty invented text, or the recorded call ends in an error, or its `output` is not the text it was given.
