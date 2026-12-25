---
type: spike
title: Spike llm-spans-identity/3
description: does an Alloy transform that strips is_llm_trace keys from Bifrost 2.7.0 SERVER spans except policy_* refusals (not IsMatch bifrost.error.type ^policy_) leave exactly one OpenObserve LLM span per call, including refused, failed, embedding and Claude Code session calls?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:45:47+00:00'
slug: llm-spans-identity
n: 3
outcome_written: true
---

# Spike llm-spans-identity/3

does an Alloy transform that strips is_llm_trace keys from Bifrost 2.7.0 SERVER spans except policy_* refusals (not IsMatch bifrost.error.type ^policy_) leave exactly one OpenObserve LLM span per call, including refused, failed, embedding and Claude Code session calls?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-llmspans/r2.py --keep-policy-refusals
```

## Outcome

Yes. Adding `and not IsMatch(attributes["bifrost.error.type"], "^policy_")` to the `delete_matching_keys` condition leaves exactly one LLM span per call in OpenObserve v1.2.0 for all 8 calls. Spans with `gen_ai_operation_name` (raw, transformed): plain, Claude Code session, `x-bf-session-id`, embedding and upstream 500 calls went (2, 1). The 403 refusal and the 401 unknown key went (1, 1), because their roots keep their keys. Sessions still lists `sess-cc1` (2 traces) and `sess-bf1`. The embedding LLM span carries the agent. 13/13 checks passed in Alloy v1.19.2.
This settles R2 if O1 uses this condition. Limits: refusal roots carry no virtual key, so they still count toward the agent warning. Only `policy_model_blocked` and `policy_access_denied` were seen. Other refusals that make no CLIENT span (budget, rate limit, bad request) are assumed to use `policy_*` too, which was not tested. Single non-streaming calls, stub upstream.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2.py`: a copy of `/tmp/claude-1000/spike-llmspans/r2.py`, which the command used
- `files/harness.py`: a copy of `/tmp/claude-1000/spike-llmspans/harness.py`, which the command used
- `files/stub_upstream.py`: a copy of `/tmp/claude-1000/spike-llmspans/stub_upstream.py`, which the command used
