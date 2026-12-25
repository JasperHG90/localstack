---
type: plan
title: 'Plan: llm-spans-identity'
description: Make each Bifrost call one LLM span in OpenObserve that carries its agent and, when the caller has one, its session, and price the flat-fee and self-hosted models at $0 from git.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:32:37+00:00'
slug: llm-spans-identity
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# llm-spans-identity

Relayed from: none

## Intent

OpenObserve Enterprise v1.2.0's AI data health panel (stream `default`)
reports, as measured today: 388 of 780 LLM spans (50%) with no
`gen_ai.agent.name`, 766 of 780 (98%) with no `gen_ai.conversation.id`, and
two unpriced models, `inkling-2-small` (570.8K tokens) and `embedding`
(141.2K tokens), counted as $0. Filtering Sessions by agent shows nothing.

Three facts from the v1.2.0 and Bifrost source explain this.

1. The panel counts a span as an LLM span when `gen_ai_operation_name` is set
   (`LLM_SPAN_COLUMN` in OpenObserve's `gen_ai_health.rs`). At ingest
   OpenObserve runs its gen_ai processing (agent mapping, session mapping,
   pricing) only on spans that pass `is_llm_trace`. That check passes on any
   of `gen_ai.operation.name`, `gen_ai.request.model`,
   `gen_ai.input.messages`, `gen_ai.agent.name`, `gen_ai.agent.id`,
   `llm.request.type`, `input` or `input.value`, among other keys.
   Bifrost 2.7.0 sends two such spans per call. The root SERVER span carries
   the session but no virtual key. The CLIENT `chat <model>` span carries the
   virtual key (so the agent, spike:llm-traces-sessions-agents/4), the
   tokens and the cost, but no session (spike:llm-traces-sessions-agents/1).
2. Sessions groups on `gen_ai_conversation_id` on any span
   (spike:llm-traces-sessions-agents/3). Its agent filter runs as
   `WHERE gen_ai_conversation_id IS NOT NULL ... HAVING max(CASE WHEN
   gen_ai_agent_name = '<agent>' ...)` (`build_latest_session_page_sql` in
   OpenObserve's `session.rs`), so the agent and the session must sit on the
   same span. Session token totals add up only the spans that carry the id,
   which is why they read 0 today.
3. Bifrost's otel plugin (v1.6.9 in Bifrost 2.7.0, unchanged in v1.7.0 in
   2.9.0 and on main) has `apply_trace_dimensions_to_child_spans`. It merges
   every `x-bf-dim-*` header onto every exported span, but skips names under
   `gen_ai.`, `session.`, `langfuse.` and other reserved prefixes. So
   `x-bf-dim-gen_ai.conversation.id`, which Hermes sends today, stays on the
   root. `x-bf-session-id` and `x-claude-code-session-id` set `session.id`
   on the root only, in every version through main. No Bifrost release puts
   the virtual key on the root or the session on the chat span, so an
   upgrade does not help (route d). An Alloy or collector processor cannot
   copy an attribute between spans: OTTL in `otelcol.processor.transform`
   sees one span with its resource and scope, and `groupbytrace` only
   batches spans by trace without giving OTTL access to the other spans
   (route c).

The route is to put the session onto the chat span and stop counting the root
span:

- Hermes sends its session as `x-bf-dim-traceloop.association.properties.session_id`.
  That name is outside Bifrost's reserved prefixes, so with
  `apply_trace_dimensions_to_child_spans` on, it reaches the chat span.
  OpenObserve's session extractor reads that key and writes
  `gen_ai.conversation.id` on the span. The chat span then holds agent,
  session, tokens and cost.
  spike:llm-spans-identity/1 shows this end to end: the chat span gets
  `gen_ai_conversation_id` next to `gen_ai_agent_name`, and Sessions filtered
  by that agent lists the session with its tokens.
- An `otelcol.processor.transform` on Alloy's OpenObserve leg only (Tempo
  keeps the raw spans) deletes the `is_llm_trace` keys from Bifrost's SERVER
  spans. Before that it sets `gen_ai.conversation.id` from `session.id` when
  the span has a session but no conversation id, so Claude Code's sessions,
  which live on the root, still group in Sessions. It leaves a root alone
  when `bifrost.error.type` starts with `policy_`: Bifrost makes no CLIENT
  span for a refused call (blocked model, unknown key), so the root is its
  only LLM span (spike:llm-spans-identity/2). The copy also skips a root
  that already carries the wrapper's or Hermes's traceloop dimension:
  without that clause, a wrapped Claude Code call shows in Sessions twice,
  once under the wrapper's id with its tokens and once as a 0-token row under
  Claude Code's own id (spike:llm-spans-identity/6). The statements are the
  ones spike:llm-spans-identity/6 ran in Alloy v1.19.2 (spike 3's, plus that
  clause); spike:llm-spans-identity/3 showed them leave one LLM span per call
  for all 8 call shapes, and spike:llm-spans-identity/5 the same for streamed
  OpenAI calls, with and without `include_usage`, and for streamed Anthropic
  `/v1/messages` calls:

  ```
  `set(attributes["gen_ai.conversation.id"], attributes["session.id"]) where resource.attributes["service.name"] == "bifrost" and kind == SPAN_KIND_SERVER and attributes["session.id"] != nil and attributes["gen_ai.conversation.id"] == nil and attributes["traceloop.association.properties.session_id"] == nil`,
  `delete_matching_keys(attributes, "^(gen_ai\\.(operation|provider|request|response|usage|input|output|system|agent|prompt|completion|tool)|llm\\.|input|output)") where resource.attributes["service.name"] == "bifrost" and kind == SPAN_KIND_SERVER and not IsMatch(attributes["bifrost.error.type"], "^policy_")`,
  ```

  with `error_mode = "ignore"` and `context = "span"`.
- Claude Code sends its own session id only in `x-claude-code-session-id`,
  which Bifrost puts on the root. A tracked wrapper,
  `new:scripts/claude_bifrost_session.sh`, which the operator installs on
  PATH ahead of `claude`, adds
  `x-bf-dim-traceloop.association.properties.session_id: <fresh uuid>` to
  `ANTHROPIC_CUSTOM_HEADERS` on each launch, keeps any headers already in
  that variable, and runs the real `claude`. The id is per launch, not Claude
  Code's own session id, so a resumed session gets a new one.

Route (a) alone empties the session count, because the chat span it keeps has
no session. Route (b) alone keeps every call counted twice and fixes neither
the double count nor the session warning on the chat span. Neither is enough
alone. The plan above uses (a)'s transform and replaces (b) with a header the
chat span receives.

Pricing. OpenObserve stores `cost_status = 'unpriced'` on a span whose model
matches no pricing definition, and `free` on one whose pattern matches the
whole model name with every tier price at 0 (`compute_usage_and_cost` in
OpenObserve's `processor.rs`). An org definition beats a built-in one. The API
is `GET`/`POST /api/default/llm/models` and `PUT /api/default/llm/models/{id}`,
and a `POST` with a name already taken is refused. spike:llm-spans-identity/4
measured it: `POST` returns 201, a duplicate name 400, `PUT` 200, and spans
after the push carry `gen_ai_usage_cost_status = 'free'`, even for a model a
built-in definition also prices. So
`scripts/openobserve_push_genai_settings.sh` also pushes one $0 definition per
model from `new:deployments/applications/openobserve/gen_ai/model_pricing.json`,
found by name and updated only when it differs, on every apply, treating 201 from `POST` as success. The script exits early
today when the stored agent mapping already matches, so the pricing push
must run before that exit, or the exit must go. The models are
the self-hosted embark ones (`embedding`, `reranker`, from
`deployments/applications/services/embark/models.json`) and the Ollama Cloud
ones Bifrost serves on a flat subscription: `inkling-2-small`,
`gpt-oss:120b`, `deepseek-v4.1-flash`, `mistral-large-4`, `clef:27b` and
`gemma4:31b`. Each pattern is `^(?:[^/]+/)?<re-escaped model>$`. Bifrost strips the
provider prefix, so OpenObserve prices the bare name, and the pattern still
matches the whole name (spike:llm-spans-identity/4). The list is fixed: a
new Ollama Cloud model a caller picks shows as unpriced until it is added to
`model_pricing.json`, and the docs say so. Spike 4's stub echoed the model
name, so the build checks live that Ollama Cloud answers with the name it
was asked for. Gemini and Typesafe bill per token and stay on
OpenObserve's built-in prices. Spans already stored keep `unpriced`, so the
panel clears as they leave its time window.

Done looks like this: one hour after deploy, the health panel's LLM span count
is about the number of Bifrost calls, not twice it. The agent warning is near
0. The session warning counts only calls with no session (OpenViking, Hermes
title generation, and Claude Code started without the wrapper), plus
policy refusals in the agent warning, since their roots carry no virtual key.
Sessions filtered by the `hermes` agent lists Hermes conversations with
non-zero tokens. The unpriced check passes.

## Problems

- P1: OpenObserve counts each Bifrost call as two LLM spans, because Bifrost's root SERVER span carries keys that pass `is_llm_trace`, and only the chat span carries the agent
- P2: The chat span, which holds the agent, tokens and cost, carries no session, because Bifrost puts `gen_ai.*` dimensions and `session.id` on the root span only
- P3: OpenObserve has no price for the self-hosted and flat-fee models, so their spans show as unpriced at $0

## Goals

- G1: Every Bifrost call shows once in OpenObserve's LLM views, with its agent, and with its session when the caller sends one
- G2: The health panel's unpriced check passes for models that cost nothing per token, and the prices come from git

## Outcomes

### O1: Bifrost's root SERVER spans stop counting as LLM spans in OpenObserve and keep their session
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/alloy.hcl`, `cli/tests/test_alloy.py`
- checked by: a test that the OpenObserve exporter is fed by an `otelcol.processor.transform` holding the two statements from spike:llm-spans-identity/6 in order (copy `session.id` only when the span has no `gen_ai.conversation.id` and no `traceloop.association.properties.session_id`, a clause the test pins, then delete the `is_llm_trace` keys on bifrost SERVER spans unless `bifrost.error.type` starts with `policy_`), while Tempo is still fed by the batch processor directly (the pending tempo-removal ticket also edits `alloy.hcl`, so whichever lands second adjusts this Tempo part of the test); then, live, the health panel's LLM span count roughly halves for the same traffic
- seen by: operator

### O2: The chat span carries the caller's session through a non-reserved Bifrost dimension
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `deployments/applications/services/bifrost.hcl`, `deployments/applications/services/hermes.hcl`, `cli/tests/test_bifrost_otel.py`, `cli/tests/test_hermes_bifrost_session.py`
- checked by: tests that the otel plugin entry sets `apply_trace_dimensions_to_child_spans: true` and that the Hermes plugin sends `x-bf-dim-traceloop.association.properties.session_id`; then, live, a Hermes chat's `chat <model>` span has both `gen_ai_conversation_id` and `gen_ai_agent_name`, and Sessions filtered by the hermes agent lists it
- seen by: operator

### O3: Each self-hosted or flat-fee model gets a $0 pricing definition pushed from git on every apply
- kind: behaviour
- goal: G2
- fixes: P3
- needs: none
- touches: `scripts/openobserve_push_genai_settings.sh`, `new:deployments/applications/openobserve/gen_ai/model_pricing.json`, `deployments/applications/services.tf`, `cli/tests/test_openobserve_agent_mapping.py`
- checked by: tests against the script's fake OpenObserve that it pushes prices even when the agent mapping already matches, that it creates a missing definition (accepting 201), updates one that differs, leaves a matching one alone, and keeps the root password off command lines; and a test that every pattern in the file matches its model's whole name with all tier prices 0
- seen by: operator

### O5: A tracked wrapper gives each Claude Code launch a session dimension the chat span receives
- kind: behaviour
- goal: G1
- fixes: P2
- needs: O2
- touches: `new:scripts/claude_bifrost_session.sh`, `new:cli/tests/test_claude_bifrost_session.py`
- checked by: tests that run the wrapper against a fake `claude` later on PATH and see `ANTHROPIC_CUSTOM_HEADERS` gain one session line with a UUID, keep the headers already set, differ between two launches, pass the arguments through, and never run the wrapper itself again
- seen by: operator

### O4: The docs say how LLM spans, sessions and prices reach OpenObserve, how to install the wrapper, and that a new Ollama model needs an entry in model_pricing.json
- kind: support
- goal: G1
- fixes: P2
- needs: O1, O2, O3, O5
- touches: `docs/reference/monitoring.md`, `.okf/components/openobserve.md`
- checked by: `kmctl check`
- seen by: operator

## Could invalidate this plan

- R1: Bifrost 2.7.0 might not copy `x-bf-dim-traceloop.association.properties.session_id` onto the `chat <model>` span, or OpenObserve v1.2.0 might not turn it into `gen_ai_conversation_id` there. Settled by spike:llm-spans-identity/1: it does both, and Sessions filtered by agent lists the session.
- R2: Stripping the root span's `is_llm_trace` keys in Alloy may hide calls whose only LLM span is the root, Claude Code's sessions, or embedding agents. spike:llm-spans-identity/2 found policy refusals lose their only LLM span; sessions and embedding agents were fine. Settled by spike:llm-spans-identity/3: the `not IsMatch(attributes["bifrost.error.type"], "^policy_")` clause keeps one LLM span per call for all 8 calls.
- R3: A $0 org definition might not mark spans `free`, or the API might refuse it. Settled by spike:llm-spans-identity/4: POST 201, duplicate 400, PUT 200, and new spans carry `free` for the bare model name.
- R4: Hermes and Claude Code stream, and every spike before it used non-streaming calls, so the dimension merge, tokens or session might not reach the chat span of a streamed call. Settled by spike:llm-spans-identity/5: streamed OpenAI calls (with and without `include_usage`) and streamed Anthropic `/v1/messages` calls each leave one LLM span, the chat span, carrying the dimension, `gen_ai_conversation_id`, the agent and the tokens, and Sessions by agent lists them.
- R5: A wrapped Claude Code call carries two session ids, Claude Code's own on the root and the wrapper's on the chat span, so O1's copy could split it into two Sessions rows. Settled by spike:llm-spans-identity/6: with `and attributes["traceloop.association.properties.session_id"] == nil` on the copy, Sessions lists only the wrapper's session with its tokens, and an unwrapped call still groups under Claude Code's id.
