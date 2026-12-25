---
type: spike
title: Spike llm-traces-sessions-agents/3
description: does OpenObserve v1.2.0's Sessions API (/api/{org}/{stream}/traces/session) list two Bifrost chat traces as one session when the conversation id is only on Bifrost's root span?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:26:15+00:00'
slug: llm-traces-sessions-agents
n: 3
outcome_written: true
---

# Spike llm-traces-sessions-agents/3

does OpenObserve v1.2.0's Sessions API (/api/{org}/{stream}/traces/session) list two Bifrost chat traces as one session when the conversation id is only on Bifrost's root span?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-llmsess/run/r2.py
```

## Outcome

Yes. Two chat calls through Bifrost 2.7.0 (prod otel entry, virtual key, via Alloy) with `x-bf-dim-gen_ai.conversation.id: s-123`, which lands only on each root `/v1/chat/completions` span, show as one session in OpenObserve Enterprise v1.2.0. `GET /api/default/default/traces/session?from=0&size=25&start_time=..&end_time=..&sort_by=end_time&sort_order=desc` (the UI's list call) returned total 1, `session_id=s-123`, `trace_count=2`. `GET .../traces/session/details?session_id=s-123&from=0&size=1000&start_time=..&end_time=..` returned both trace ids, 18 tokens each. The server groups on `gen_ai_conversation_id` (or `llm_session_id`) on any span, so child spans do not need the id; `apply_trace_dimensions_to_child_spans` was not needed and not tested.
Caveat: the session list row shows 0 tokens and cost and `first_user_message: null`, because it sums only spans that carry the id, and the root span has 0 tokens (`disable_root_span_content`). Details per trace are right.
This settles R2. Limits: two non-streaming calls, fake upstream, API checked, not the browser UI.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2.py`: a copy of `/tmp/claude-1000/spike-llmsess/run/r2.py`, which the command used
- `files/harness.py`: a copy of `/tmp/claude-1000/spike-llmsess/run/harness.py`, which the command used
- `files/fake_openai.py`: a copy of `/tmp/claude-1000/spike-llmsess/run/fake_openai.py`, which the command used
