---
type: spike
title: Spike llm-spans-identity/2
description: 'does stripping the is_llm_trace keys from Bifrost 2.7.0 SERVER spans in Alloy (after copying session.id to gen_ai.conversation.id) lose LLM spans OpenObserve v1.2.0 needs: refused or failed calls, Claude Code sessions, embedding calls?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:44:41+00:00'
slug: llm-spans-identity
n: 2
outcome_written: false
---

# Spike llm-spans-identity/2

does stripping the is_llm_trace keys from Bifrost 2.7.0 SERVER spans in Alloy (after copying session.id to gen_ai.conversation.id) lose LLM spans OpenObserve v1.2.0 needs: refused or failed calls, Claude Code sessions, embedding calls?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-llmspans/r2.py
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
