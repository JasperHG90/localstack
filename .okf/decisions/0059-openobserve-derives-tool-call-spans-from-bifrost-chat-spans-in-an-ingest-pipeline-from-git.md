---
type: decision
title: "ADR 0059: OpenObserve derives tool-call spans from Bifrost chat spans in an ingest pipeline from git"
description: "An OpenObserve ingest pipeline from git adds one execute_tool row per tool call in a Bifrost chat span, not Alloy or Hermes."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-12T11:06:58Z
status: stable
sources:
  - resource: "deployments/applications/openobserve/gen_ai/tool_call.vrl"
  - resource: "deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json"
  - resource: "scripts/openobserve_push_genai_settings.sh"
related:
  - /decisions/0046-openobserve-dashboards-are-json-files-in-git-pushed-on-every-apply.md
verified:
  - by: human:JasperHG90
    at: 2026-12-12T18:42:54Z
---

# ADR 0059: OpenObserve derives tool-call spans from Bifrost chat spans in an ingest pipeline from git

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

OpenObserve's Session view and Tool Hotspots count a tool call only as a span
whose `gen_ai_operation_name` is `execute_tool`. No setting maps anything else
onto it (spike:openobserve-tool-calls/1). Nothing in the cluster sends such a
span, so every session showed 0 tool calls, although
each Bifrost chat span lists the calls the model asked for in
`gen_ai.output.messages`.

Something has to add one span per tool call. Alloy's OTTL transform cannot add
a span, and a single VRL function cannot fan a record out in a traces pipeline
(spike:openobserve-tool-calls/2).

### Who this affects

The operator, who reads sessions in OpenObserve, and anyone who changes
Bifrost's otel plugin, the Alloy trace path or the gen_ai settings push.

## Decision

A realtime OpenObserve pipeline on the `default` traces stream keeps every
span and adds an `execute_tool` row for each tool call in a chat span's reply.
It sends each chat span down 8 branches, and branch i turns call i into a row.
`scripts/openobserve_push_genai_settings.sh` pushes the VRL function and the
pipeline from git on every apply, like the agent mapping. It works for Hermes
and Claude Code with config only. An Alloy transform was rejected because it
cannot add spans. Tool spans from Hermes were rejected because they need a
Hermes plugin and trace propagation into Bifrost, and they would still leave
Claude Code at 0.

- The pipeline and its functions **MUST** come from git, and the push
  **MUST** write only what differs.
- A derived row **MUST NOT** carry tokens, cost, model or messages, so it adds
  nothing to the session's totals.
- The function **MUST** read only the reply, never the input messages, so a
  call counts once.
- Another realtime pipeline on the `default` traces stream **MUST** join this
  one, because OpenObserve allows only one per source stream.

## Consequences

### What becomes easier

- The Session view shows a tool count and Tool Hotspots names the tools for
  every caller of Bifrost.
- Later derived fields for traces have a place to go, in git.

### What becomes harder

- A tool row means the model asked for the tool, not that it ran or worked,
  and its duration is 0.
- Changing the row's shape means editing VRL, which no local tool checks. The
  docker test in `cli/tests/test_openobserve_tool_calls.py` runs it on the
  production image.

### Risks we accept

- A reply with more than 8 calls counts 8.
- A change to how Bifrost writes `tool_calls` drops the count to 0 without an
  error.
- Spans ingested before the first push keep a count of 0.

## Revisit when

- Hermes or Claude Code sends its own `execute_tool` spans. Then this pipeline
  would count each call twice.
- OpenObserve can count tool calls from output messages, or a VRL function can
  return several records in a traces pipeline.

## Corrections

- 2026-12-12: the realtime pipeline of 8 VRL functions is superseded by [ADR 0061](0061-openobserve-derives-tool-call-spans-with-one-scheduled-sql-pipeline.md).
