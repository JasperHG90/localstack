---
type: plan
title: 'Plan: llm-traces-sessions-agents'
description: Give every Bifrost LLM span an agent in OpenObserve through an org agent mapping on the virtual key name, and group Hermes chats into OpenObserve sessions with a per-request header from the repo's Bifrost provider plugin.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:16:47+00:00'
slug: llm-traces-sessions-agents
epic: grafana-to-openobserve
depends_on: []
priority: null
schema_version: '2.0'
---

# llm-traces-sessions-agents

Relayed from: none

## Intent

OpenObserve v1.2.0 Enterprise has an LLM section whose Sessions view groups
spans on the column `gen_ai_conversation_id` and whose Agents view groups on
`gen_ai_agent_name` (spike:mlflow-to-openobserve/1,
spike:llm-traces-sessions-agents/3, spike:llm-traces-sessions-agents/4).
Bifrost 2.7.0 sets neither on the spans it sends through Alloy
(spike:bifrost-genai-traces/1), so both views are empty today
(`.okf/components/openobserve.md`, "Sessions stays empty"). Research of the
2.7.0 source says Bifrost never sets `gen_ai.agent.*` or
`gen_ai.conversation.id` itself, so an upgrade does not help. This ticket
fills both views without one.

Agents. OpenObserve keeps a per-org agent mapping that names the span fields
it reads an agent from at ingest. On v1.2.0, `GET
/api/default/settings/gen_ai/agent_mapping` returns four keys,
`agent_name_fields`, `agent_id_fields`, `env_fields` and `version_fields`,
and a `PUT` of that four-key body with `agent_name_fields:
["bifrost.virtual_key.name"]` is stored and echoed back
(spike:llm-traces-sessions-agents/4). Every Bifrost call carries a virtual
key, and Bifrost writes its name on the `chat <model>` span, the only span
that carries it (spike:llm-traces-sessions-agents/1), so that span gains
`gen_ai_agent_name=<key name>`. A JSON file in git,
`new:deployments/applications/openobserve/gen_ai/agent_mapping.json`, holds
all four keys: `agent_name_fields` `["bifrost.virtual_key.name"]` and the
other three as empty lists. A new script,
`new:scripts/openobserve_push_genai_settings.sh`, runs on every apply from a
`terraform_data` in `deployments/applications/services.tf`, built like
`terraform_data.openobserve_alerts` and `scripts/openobserve_push_alerts.sh`:
same tunnel, root login from Vault and health wait. It GETs the stored
mapping, compares it with the file, and PUTs the whole four-key file only
when they differ. The file names a field, never a key value, so no key name
reaches git. Each caller (hermes, openviking, router, kmctl-ci and the keys
in git-ignored tfvars) then shows as its own agent.

Sessions, Hermes only. The repo owns Hermes's Bifrost provider: the
`ProviderProfile` drop-in plugin that
`deployments/applications/services/hermes.hcl` writes (around line 163) into
the job's model-providers/bifrost folder, on hermes-agent v0.23.4
(`applications/hermes/Dockerfile`). In v0.23.4, `request_headers` gets no
session id and core memoizes it, and `default_headers` is static, so neither
can carry a session. `build_api_kwargs_extras` does get `session_id`, and
its second return value is merged into the request's keyword arguments, so
an `extra_headers` entry there becomes a per-request HTTP header. Upstream's
own OpenRouter profile sends `x-grok-conv-id` this way. The plugin becomes a
`ProviderProfile` subclass whose `build_api_kwargs_extras` returns
`({}, {"extra_headers": {"x-bf-dim-gen_ai.conversation.id": session_id}})`
when Hermes passes a session id, and `({}, {})` otherwise. The tested code is
`.loop/spikes/llm-traces-sessions-agents/2/files/plugin_init.py`
(spike:llm-traces-sessions-agents/2): on the gateway
chat path every main-loop call, tool-loop follow-ups included, sent the
session id, the same value for every turn of one conversation. Bifrost turns
the header into column `gen_ai_conversation_id` on the root
`/v1/chat/completions` span only (spike:llm-traces-sessions-agents/1), and
the Sessions API groups on it from any span: two calls with one id came back
as one session with `trace_count` 2 (spike:llm-traces-sessions-agents/3).
The value is Hermes's own generated session id, not a chat title or a
person. The Python goes inside a jobspec heredoc, so it may hold no `${`
(Terraform) and no `{{` (consul-template).

`x-bf-session-id` would work as well: it lands as both `session_id` and
`gen_ai_conversation_id` on the root span, with no Alloy transform
(spike:llm-traces-sessions-agents/1). The plan keeps the dim header because
the plugin was tested with it.

Hermes's `session_id` is used, not `cache_scope_id`. Hermes starts a new
session id when context compression rotates a long chat, so a compressed
long chat shows as two sessions.

Known gaps, accepted:

- The session list row shows 0 tokens and cost and no first user message,
  because it sums only spans that carry the id, and the root span has 0
  tokens under `disable_root_span_content`. The session's detail view shows
  each trace's tokens correctly (spike:llm-traces-sessions-agents/3).
- The agent name is on the `chat <model>` span and the conversation id on
  the root span, so neither span carries both.
- The mapping applies at ingest only: spans from before the first push get
  no agent. The agent list lags ingest by tens of seconds
  (spike:llm-traces-sessions-agents/4).
- Hermes's auxiliary calls, such as the session title, carry no session id
  (spike:llm-traces-sessions-agents/2). They still get an agent.
- The empty `agent_id_fields`, `env_fields` and `version_fields` replace
  OpenObserve's defaults for those keys.
- Telegram was not driven in a spike. It builds the agent through the same
  transport as the gateway path that was tested, so the post-apply check
  below is where it is proven.

Out of scope: OpenViking (a background caller with no sessions), Open WebUI
(not deployed), embark, an Alloy transform, and a Bifrost upgrade.

Outcome that shows it worked: after the apply, a two-message Hermes chat on
Telegram shows in OpenObserve's Sessions view as one session holding both
calls, and Bifrost calls made after the push show in the Agents view under
their virtual key's name (hermes, openviking).

## Problems

- P1: Bifrost's LLM spans in OpenObserve carry no agent field, so the Agents view is empty and calls from different callers cannot be told apart there
- P2: Hermes's calls to Bifrost carry no session id, so OpenObserve's Sessions view is empty and one chat's calls cannot be read together

## Goals

- G1: Every Bifrost call made after the push shows in OpenObserve's Agents view under its virtual key's name, set from git on every apply
- G2: One Hermes chat shows as one session in OpenObserve's Sessions view

## Outcomes

### O1: OpenObserve's agent mapping reads the agent from bifrost.virtual_key.name, pushed from git on every apply when it differs
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/openobserve/gen_ai/agent_mapping.json`, `new:scripts/openobserve_push_genai_settings.sh`, `deployments/applications/services.tf`, `new:cli/tests/test_openobserve_agent_mapping.py`
- checked by: a pytest running the push script against a fake OpenObserve (one PUT of all four keys on a missing or changed mapping, no PUT on a match), and after the apply an Agents view listing hermes and openviking
- seen by: operator

### O2: Hermes's Bifrost provider plugin sends its session id as x-bf-dim-gen_ai.conversation.id on every main-loop call
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/applications/services/hermes.hcl`, `new:cli/tests/test_hermes_bifrost_session.py`
- checked by: a pytest loading the rendered plugin with a stub ProviderProfile and checking the header for a session id and its absence without one, and after the apply a two-message Telegram chat showing as one session
- seen by: operator

### O3: The OpenObserve knowledge page says how agents and sessions are filled and lists the known gaps
- kind: support
- goal: G1
- fixes: P1
- needs: O1, O2
- touches: `.okf/components/openobserve.md`
- checked by: `kmctl check`
- seen by: nobody

## Could invalidate this plan

- R1: Bifrost 2.7.0 may drop or rename a dotted dim header, so `x-bf-dim-gen_ai.conversation.id` never lands as column `gen_ai_conversation_id`. Settled by spike:llm-traces-sessions-agents/1: it lands on the root span, and `x-bf-session-id` would too.
- R2: OpenObserve v1.2.0's Sessions view may not list a conversation id set only on Bifrost's root span. Settled by spike:llm-traces-sessions-agents/3: one session, `trace_count` 2; the list row's 0 tokens is a known gap.
- R3: The agent mapping API may be absent or shaped differently in v1.2.0, or may not take `bifrost.virtual_key.name`. Settled by spike:llm-traces-sessions-agents/4: the four-key PUT works in dotted or column form and applies at ingest to the `chat <model>` span.
- R4: In hermes-agent v0.23.4, an `extra_headers` entry returned by a drop-in plugin's `build_api_kwargs_extras` may not reach the wire, or `session_id` may be empty. Settled by spike:llm-traces-sessions-agents/2: every main-loop call on the gateway path sent a stable, non-empty session id.
