---
type: decision
title: "ADR 0061: OpenObserve derives tool-call spans with one scheduled SQL pipeline"
description: "One scheduled OpenObserve pipeline runs a SQL file from git every minute, 10 minutes late, and writes one execute_tool row, with arguments and result, per answered tool call."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-12T19:56:34Z
status: draft
sources:
  - resource: "deployments/applications/openobserve/gen_ai/tool_calls.sql"
  - resource: "deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json"
  - resource: "scripts/openobserve_push_genai_settings.sh"
related:
  - /decisions/0059-openobserve-derives-tool-call-spans-from-bifrost-chat-spans-in-an-ingest-pipeline-from-git.md
---

# ADR 0061: OpenObserve derives tool-call spans with one scheduled SQL pipeline

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

[ADR 0059](/decisions/0059-openobserve-derives-tool-call-spans-from-bifrost-chat-spans-in-an-ingest-pipeline-from-git.md)
added an `execute_tool` row per tool call with a realtime pipeline. A VRL
function cannot fan one record out there, so the pipeline sent each chat span
down 8 branches, one function per call index. A reply with more than 8 calls
counted 8, and the push kept 8 copies of one function in step with a 21-edge
graph.

OpenObserve's scheduled pipelines run SQL, and SQL can `unnest` a span's calls
into as many rows as there are calls (spike:openobserve-tool-calls-sql/3). The
operator also wants each row to show what the tool got and returned. Only the
next request, which sends the results back, holds both.

### Who this affects

The operator, who reads sessions in OpenObserve, and anyone who changes
Bifrost's otel plugin or the gen_ai settings push.

## Decision

A scheduled pipeline named `tool_calls` runs
`deployments/applications/openobserve/gen_ai/tool_calls.sql` over each minute
of the `default` traces stream, 10 minutes after the minute ends, and writes
the rows back into `default`. The SQL has no cap on calls, and the whole
derivation is one file. The realtime pipeline was rejected because of its cap
and its 8 functions. A wider realtime graph (16 or 32 branches) was rejected
because it only moves the cap.

- The SQL **MUST** live in its own file, and the push **MUST** merge it into
  the pipeline, so the pipeline file holds no SQL.
- The SQL **MUST** read only chat spans, and in each only the last assistant
  message's calls and the results after it, cut out of the history with string
  functions before any parsing. Numbering a 1 MB history once ran OpenObserve
  out of memory (spike:openobserve-tool-call-payloads/3).
- A result **MUST** pair with its call by id, and by position in a span where
  no id matches, because Claude Code's ids never match
  (spike:openobserve-tool-call-payloads/4).
- A row **MUST** carry the arguments and result in `gen_ai_tool_call_*` and in
  `gen_ai_input/output_messages`, which the v1.2.0 tool card prints, and
  **MUST NOT** carry tokens, cost or model.
- The push **MUST** update a stored pipeline in place, because a delete and
  create resets the run cursor and rereads old windows, and it **MUST** fail
  when two pipelines share the name.
- The delay **MUST** stay longer than the longest a chat call can run, because
  a window is read once: Bifrost's timeouts and retries allow about 6 minutes,
  and the worst lag seen on prod was 81 s (spike:openobserve-tool-calls-sql/5).

## Consequences

### What becomes easier

- Every answered call counts, however many a span holds, with its arguments
  and result.
- A change to the row's shape is one SQL edit, which the docker test runs on
  the production image.

### What becomes harder

- Tool rows show up about 10 minutes after the call, not at ingest.
- A run that fails, or OpenObserve down for longer than its ingest limit
  allows (5 hours), loses that window's rows for good.

### Risks we accept

- A call whose result never went back to the model gets no row. A caller that
  resends the same calls and results gets two: 5 in 1541 over 7 days
  (spike:openobserve-tool-call-payloads/6).
- At the cutover, a chat span that started before it and arrived after it
  gets no rows (spike:openobserve-tool-calls-sql/4). If the push fails between
  deleting the old pipeline and creating this one, the calls until the next
  apply are lost too.
- A chat call that runs longer than the delay is never counted.

## Revisit when

- OpenObserve can count tool calls from chat messages itself.
- Hermes or Claude Code sends its own `execute_tool` spans: each call would
  then count twice.
- Bifrost's timeouts grow past the delay.

## Supersedes

- The realtime pipeline of 8 VRL functions of [ADR 0059](0059-openobserve-derives-tool-call-spans-from-bifrost-chat-spans-in-an-ingest-pipeline-from-git.md): one scheduled SQL pipeline counts every call, with no cap of 8.
