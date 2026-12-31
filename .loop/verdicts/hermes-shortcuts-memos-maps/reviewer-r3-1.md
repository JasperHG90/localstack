---
type: verdict
title: 'Verdict: hermes-shortcuts-memos-maps reviewer round 3'
description: 'reviewer verdict for round 3 of hermes-shortcuts-memos-maps: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T01:28:30+00:00'
slug: hermes-shortcuts-memos-maps
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

Pass. f1 is fixed: I found no call that gets past the guard with a question that hides something. A guard that fails does block the call. Nothing else changed since round 2, and what I checked in rounds 1 and 2 still holds.

## Checked

- **Scope.** The diff from the round 2 tree touches the guard, ADR 0082 and one test file. The rest of the change was read in full in round 1, and its fixes in round 2.
- **Gates.** The stamp on c0dfeda6 is green, all 14 results. I did not repeat it. I ran test_mac_tools.py and test_hermes_on_macbook.py: 145 passed.
- **The question.** I ran the guard beside Hermes 1.1.2's own `_display_invocation`, on Linux from the source copy. The private key, JSON password, `PASSWORD=`, `--password`, URL and phone number forms are refused. Then 20,000 random mixes of quotes, key words, tokens, links, blanks and key markers: 5,792 passed the guard, and the card showed every one of them whole. The gateway masks the text a second time before it sends it, and that changed none of them either.
- **A failing hook.** The claim is right. With `agent.redact` missing, `readable` raises ImportError. In Hermes, `_run_hook_callbacks` (`hermes_cli/plugins_dispatch.py:432`) catches it and, because `pre_tool_call` is in `_HOOK_TIMEOUT_FAIL_CLOSED_HOOKS`, adds a block directive. A timeout does the same. The outer callers do ignore errors, but this one never reaches them. I read this in the source and did not run it through Hermes.
- **The Mac.** The guard in `/opt/data/plugins` has the same SHA-256 as the one in the worktree.
- **Rows.** r1 to r12 assert their `fails_when`, as in round 1. r13 (judgment): spike 4's record meets the row and names the exception that applied.
- **Texts.** ADR 0082 and the refusal text say what the guard does.

## Findings

- **f1 (resolved).** `deployments/applications/services/hermes/mac_tools_guard.py`, `readable`: compares the arguments as the card writes them with what Hermes would show, and refuses any difference. The test has a case for a masked secret and one for a phone number.
- **f2 (resolved).** `applications/mac-tools/server.py`, `speech`.
- **f3 (resolved).** The two tests added in round 2.

## Notes

- Still not seen live, as spike 4 says: the question in Telegram, a real shortcut run and a real recording. Try the first shortcut with one that does no harm.
- A shortcut that needs a phone number as input cannot run this way. ADR 0082 says so. The user page does not, and the refusal text tells Hermes.
