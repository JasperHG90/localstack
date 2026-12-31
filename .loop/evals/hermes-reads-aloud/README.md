---
type: eval
title: 'Eval: hermes-reads-aloud'
description: 'Definition of done for hermes-reads-aloud: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T13:17:26+00:00'
slug: hermes-reads-aloud
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: beda1eca2c256d8799e52071923ef9006a383275198095d8eadb29ad97ea6796
  at: '2026-12-31T13:17:26+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: read_aloud hands a text of 10000 characters whole to the shortcut `Say on the Mac` in one run, and answers while that run still speaks.
  Fails when: In the new test test_a_long_text_is_read_aloud_in_one_run, the folder Hermes of the `shortcuts` stand-in holds `Say on the Mac` and one other shortcut, and the stand-in's `run` first waits for a file the test makes only after read_aloud has returned, then reads its --input-path and records it. The row fails if read_aloud raises for the 10000 characters, if it has not returned before the run ends, if the recorded calls hold more or fewer than one `run`, if that run's identifier is not that of `Say on the Mac`, or if the text it recorded differs from the text given.
- r2: read_aloud runs no other shortcut when `Say on the Mac` is not in the folder Hermes.
  Fails when: In the new test test_reading_aloud_runs_no_other_shortcut, the folder Hermes of the `shortcuts` stand-in holds only a shortcut with another name, and read_aloud raises no ToolError that names `Say on the Mac`, or the stand-in records any `run` call.
- r3: read_aloud refuses a text of more than 10000 characters.
  Fails when: In the new test test_a_text_over_the_limit_is_not_read_aloud, `Say on the Mac` is in the folder, and read_aloud with 10001 characters raises no ToolError that contains 10000, or the stand-in records any `run` call.
- r4: read_aloud refuses a second text while the first is being read, and takes a new one once the first has ended.
  Fails when: In the new test test_only_one_text_is_read_aloud_at_a_time, a second read_aloud during the first run raises no ToolError, or adds a `run` call, or ends the first run; or, after the first run has ended by itself, a further read_aloud raises an error or adds no `run` call.
- r5: When the run of `Say on the Mac` fails at once, read_aloud gives an error instead of saying that the voice started.
  Fails when: In the new test test_a_voice_that_fails_at_once_is_an_error, the stand-in answers `list`, then on `run` prints `no voice today` to stderr and exits with status 1 at once, and read_aloud raises no ToolError, or the error does not contain `no voice today`.
- r6: stop_reading ends the voice that read_aloud started.
  Fails when: In the new test test_stop_reading_ends_the_voice, the stand-in's `run` records its process id and would go on for 60 seconds, as Apple's program does while it speaks, and records which signal it gets. The row fails if stop_reading raises, if the signal recorded is not SIGINT (the one spike:hermes-reads-aloud/1 showed to silence the Mac), or if that process still runs 5 seconds after stop_reading has returned.
- r7: Hermes's configuration asks the operator before read_aloud and not before stop_reading, and MacTools's window marks the same.
  Fails when: In the new test test_reading_aloud_asks_first_and_stopping_does_not, which reads approvals.tools from the rendered Hermes config.yaml and the output of `server.py overview` that the window shows, mcp__mac__read_aloud is not `ask` in the configuration, or mcp__mac__stop_reading is `ask` there, or the overview does not list read_aloud with asks true, or does not list stop_reading with asks false.
- r8 (judgment): On the Mac, Hermes reads a long text aloud to its end after the operator answered one question.
  Fails when: No spike under .loop/spikes/hermes-reads-aloud/ after spike 3 records a request in the operator's Telegram chat, with an invented text of at least 2000 characters, that this ticket's read_aloud on the Mac carried out; or the recorded request took more than one question or more than one read_aloud call; or the operator had chosen session or always for this tool before, so that the count of questions shows nothing; or the voice did not reach the last sentence.
