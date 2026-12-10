---
type: spike
title: Spike llm-spans-identity/3
description: does an Alloy transform that strips is_llm_trace keys from Bifrost 2.7.0 SERVER spans except policy_* refusals (not IsMatch bifrost.error.type ^policy_) leave exactly one OpenObserve LLM span per call, including refused, failed, embedding and Claude Code session calls?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:45:29+00:00'
slug: llm-spans-identity
n: 3
outcome_written: false
---

# Spike llm-spans-identity/3

does an Alloy transform that strips is_llm_trace keys from Bifrost 2.7.0 SERVER spans except policy_* refusals (not IsMatch bifrost.error.type ^policy_) leave exactly one OpenObserve LLM span per call, including refused, failed, embedding and Claude Code session calls?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-llmspans/r2.py --keep-policy-refusals
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2.py`: a copy of `/tmp/claude-1000/spike-llmspans/r2.py`, which the command used
- `files/harness.py`: a copy of `/tmp/claude-1000/spike-llmspans/harness.py`, which the command used
- `files/stub_upstream.py`: a copy of `/tmp/claude-1000/spike-llmspans/stub_upstream.py`, which the command used
