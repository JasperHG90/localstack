---
type: verdict
title: 'Verdict: hermes-plan-buttons reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-plan-buttons: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T14:25:13+00:00'
slug: hermes-plan-buttons
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. Crossed taps, who may tap, and restarts hold up in the code and in the tests. One small, non-blocking finding: a rare error while the buttons are edited loses the result message.

## Checked

- **Gates:** `gate_stamp` is green at fingerprint `0de1153d1308`: pre_commit, cli_tests and rows r1 to r7.
- **Double and crossed taps:** the state is read and acted on inside `deciding`, and `post`, `drop` and `build` take the same RLock, so a command and a tap go one after the other. The later one finds the draft decided.
- **Locks:** holding `deciding` while Hermes's own webhook is called does not deadlock. Hermes 1.1.2 runs taps in `asyncio.to_thread` and sync commands on the gateway's pool, never on the event loop. The `remember` hooks that the webhook reaches use only the store.
- **Who can tap:** Hermes checks the person first, then `is_operator` wants Telegram, and the person and the chat both equal to the home channel. The refusal holds nothing of the draft.
- **Telegram failures:** a result that Telegram refuses stays in `messages` and goes out with a later look. An edit that fails with OSError is logged and the result still goes out. Other errors: f1.
- **Rows r1 to r5, by mutation in a scratch copy:** tests failed without the lock, without the check on offered buttons, without the operator check, without the chat check, with a wrong edit method, and with buttons under every piece. Dropping the handling of a failed edit failed no test (f1).
- **Row r6:** the test runs the real block of `start.sh` and reads the commit. The id 369121694 is `localstack-hermes[bot]`, type Bot, on GitHub. Both jobs set `GIT_PUSH_PROXY` and have version 0.1.5.
- **Row r7 and docs:** I read step 4, the component page and the docstrings against the code.

## Findings

- **f1** (bug, not blocking): in `pressed()`, `ship.tell(said)` comes after the `editMessageReplyMarkup` call, whose `except` takes only OSError and ValueError. `send_messages` in `github_ship.py` already notes that http.client has errors that are no OSError. I made the edit raise `IncompleteRead`: the draft was dropped, no message was sent, and the handler raised. A next tap says only "This was decided before." Send the result before the edit, or catch `Exception` as `send_messages` does, and add a test in which the edit fails.

## Notes

- After a decision by command the buttons stay until someone taps one. The how-to's "The buttons go away when nothing is left to decide" is a little broad, but the tap is harmless and clears them.
- `build()` still says "Send the command again" when GitHub does not answer, also after a tap. It is usable advice, since the command works too.
- The image 0.1.5 has to be pushed before the apply. I did not check the registry.
