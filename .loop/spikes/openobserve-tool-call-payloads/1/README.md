---
type: spike
title: Spike openobserve-tool-call-payloads/1
description: On the production OpenObserve image, does a scheduled pipeline running the pairing SQL write execute_tool rows that keep gen_ai_tool_call_arguments/result and gen_ai_input/output_messages, one per answered call of the last assistant message only, with no rereads?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T21:31:50+00:00'
slug: openobserve-tool-call-payloads
n: 1
outcome_written: true
---

# Spike openobserve-tool-call-payloads/1

On the production OpenObserve image, does a scheduled pipeline running the pairing SQL write execute_tool rows that keep gen_ai_tool_call_arguments/result and gen_ai_input/output_messages, one per answered call of the last assistant message only, with no rereads?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/e2e.py /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/pay.sql /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/pipe.json
```

## Outcome

Settles risk 1 (pairing SQL and stored fields), on a local OpenObserve at the production digest with one invented chat span whose input history holds an older answered call, then a last assistant message with 3 calls, 2 of them answered.

- The SQL numbers the messages with `unnest(range(CAST(1 AS BIGINT), CAST(array_length(msgs) AS BIGINT) + 1))` (`range` refuses the Decimal that `array_length` + 1 gives), finds the last assistant message per span, and joins its `tool_calls` to the `role: tool` messages after it by id. It returned exactly the 2 answered calls of the last message: not the older call in the history, and not the unanswered one.
- A scheduled pipeline running it (delay 0, `start_at` 2 minutes back) wrote those 2 `execute_tool` rows into `default`. They keep `gen_ai_tool_call_arguments`, `gen_ai_tool_call_result`, `gen_ai_input_messages` (the arguments) and `gen_ai_output_messages` (the result, JSON or plain text), with the chat span as parent and the session id. Nothing on the pipeline's write path strips them.
- One minute later there were still 2 rows: no window was reread.
- The v1.2.0 tool card (`web/src/plugins/traces/ThreadToolCalls.vue` at tag v1.2.0) prints `formatToolPayload(getInputRaw(tool))` as Arguments and `formatToolPayload(getOutputRaw(tool))` as Result, where `getInputRaw` is `gen_ai_input_messages` and `getOutputRaw` is `gen_ai_output_messages`, pretty-printing a JSON string. So the raw arguments string and the raw result are the shape to write, not a message array.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/e2e.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/e2e.py`, which the command used
- `files/pay.sql`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/pay.sql`, which the command used
- `files/pipe.json`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/pipe.json`, which the command used
