---
type: verdict
title: 'Verdict: hermes-guard-automatic-turns reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-guard-automatic-turns: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T20:55:33+00:00'
slug: hermes-guard-automatic-turns
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the operator asked. I found no call that an automatic turn gets past the guard, and no typed turn that is now refused beyond what the plan accepts. One small departure from the plan is left, f1. It fails closed, so it does not block.

## Checked

**Gates.** I did not run a new stamp. The recorded stamp for this tree (fingerprint f345daa5) is green: `pre_commit`, `cli_tests` and rows r1 to r20, none cached. I ran `tests/test_mac_tools.py` in the worktree myself: 190 passed.

**Do the tests catch a broken guard?** I broke a copy of the guard in nine ways, and each one made the expected tests fail: each mark ignored in turn, a missing mark taken as off, `session_search` and the brief judged by the chat only, `steer` refused everywhere, `steer` compared without strip and lower, `steer` not seen in `tool_call`, and all of `delegate_task` refused.

**Passing although automatic, in the source of 1.1.2:**
- `tool_call`: the agent loop unwraps a single local call before the hook (`agent/tool_executor.py`, `_unwrap_tool_search_call`), so the hook sees the real name and parsed arguments. The other path, `handle_function_call`, calls itself for the inner tool with `skip_pre_tool_call_hook=False`. Batches of local tools are refused and connector batches run the hook per entry. So a JSON escape that hides `steer` or `mcp__mac__` from the wrapper's text is still judged on the inner call.
- Spellings of `steer`: Hermes uses `(action or "").strip().lower()`, the same as the guard. Argument repair runs after the hook but does not turn another value into `steer`. A value that is no string raises in Hermes.
- `continue` starts the child in the automatic turn's own context. `list` and `stop` send no text.
- `execute_code` takes a new context for each cell and refuses late calls. Its tools include none that the guard keeps.
- Events built without `internal`: `/retry`, `/queue`, `/steer`, a leftover steer and the first `/goal` round all come from the operator. Loop, heartbeat, process, handover and plugin starts set `internal`, and a stored row gets it back on restore.

**Exceptions in the hook.** Hermes turns a raise or a timeout of a `pre_tool_call` callback into a refusal (`hermes_cli/plugins_dispatch.py`). The callback runs in a copy of the caller's context, so the message reaches it.

**Morning brief.** The scheduled-job branch never calls `turn_problem()`, and its checks are unchanged.

**Pull request 282.** I merged commit cf4ab9355 with this change in a scratch folder. The code, the tests and the component page merge cleanly. Git reports two conflicts: the docstring of `mac_tools_guard.py`, where both paragraphs stay, and the version and description in `mac_tools_guard.yaml`. With those resolved all 191 tests pass, and `market_add_file` is refused before the turn is looked at. The merged description must keep "and market_add_file to all" and the new wording about the turn, with version 1.4.0.

**r21, judged by reading.** Holds. The guard's docstring, the yaml description, the how-to and the component page all ask for the operator's message. What they say on delegated work, `/goal resume` and a message that joins a running automatic turn agrees with the code and the spike.

**Repo rules.** No personal or client data in the added lines. The corrections in ADRs 0081 and 0090 are dated and leave the bodies alone.

## Findings

**f1**: the plan says "The guard reads the message only for a call it has to judge. After an update that moves it, other tools keep working". `guard()` instead calls `turn_problem()` on every call in the chat. For a missing name that is harmless, because the error is caught. I ran the guard with a `_SESSION_TURN_EVENT` that exists but has no default and is not set: both `terminal` and `mcp__mac__events` raised LookupError, which Hermes turns into a refusal. 1.1.2 sets `default=None`, so this cannot happen today. Either ask for the turn only inside the judged branches, or also catch LookupError, and add that state to the test of row r14. Not blocking: it fails closed, the fix is plain and the tests cover the branches.

## Notes

- An automatic `tool_call` that starts a new child whose task text has the word "steer" can be refused. The plan review accepted that.
- The live check in O1 (one typed question and one `/loop` tick) is still to do after the deploy.
