---
type: verdict
title: 'Verdict: hermes-reads-aloud plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-reads-aloud: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T13:05:29+00:00'
slug: hermes-reads-aloud
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach fits the request and Hermes's approval code. One listed risk is not settled by the evidence cited for it: nobody has seen the shortcut speak a long text to its end. One more muted spike answers it.

## Checked

By reading only. I ran no tests and did not touch the Mac.

- **Spike 1.** Read its README, output, run.json and script. The interrupt half of R1 holds: interrupted at 13:44:29, speaker off at 13:44:31.
- **One question for the whole text.** In a local copy of Hermes 1.1.2, `approval/tool_policy.py` cuts only the text it shows, at 600 characters. The approval covers a hash of the full arguments. So a long text gets one question and is not refused for its length.
- **The guard.** `mac_tools_guard.py` applies its 500-character rule only to `shortcuts_run`. It still limits every `mac` tool to the operator's Telegram chat. It needs no change for `read_aloud`.
- **Speaking after the tool has answered.** The `mac` server has no `max_lifetime_seconds` or idle limit in config.yaml, so those settings do not restart it while it speaks.
- **Facts against prose.** Problem, goal, outcomes, kinds and needs match the intent.

## Findings

**p1 (premise, blocking).** R1 asks whether the shortcut could stop early on a long text. The script sends the interrupt after `sleep 30`, and the spike's own outcome says a long text to its very end is not covered. The plan still states that it speaks 6000 characters without a gap. If Shortcuts ends a run after some minutes, one run per text does not work, and the server would have to split the text itself, which brings back the gaps the plan promises to remove.

Question for the next spike: does `Say on the Mac`, muted and not interrupted, speak the same text of about 6000 characters to its end? Record when the program exits, its exit code, and when the speaker goes on and off. Compare the length with the time the same voice needs for the text, so that an early stop shows.

## Notes

These do not need a second look.

- `cli/tests/test_hermes_on_macbook.py` is not in O1's `touches`, but must change. On main it expects `shortcuts_run` to be the only tool that asks, and exactly 32 others.
- The server talks to Hermes over stdin and stdout, so the voice program should inherit neither. The spike used `</dev/null`.
- The `shortcuts-take-text` worktree does not have the MacTools window that is on main, so this ticket should start after both are together.
- ADR 0082 says the question MUST show the whole input. O2 has to state the exception for `read_aloud` and why it is safe.
