---
type: plan
title: 'Plan: bifrost-guard-plugin'
description: Mask secrets, Dutch IBANs and labeled BSNs in prompts with agentgateway's built-in pattern guard, before a model provider sees them.
slug: bifrost-guard-plugin
depends_on: []
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-15T05:47:37+00:00'
---

# bifrost-guard-plugin

Relayed from: none

## Intent

agentgateway replaces a secret in a prompt with `<masked>` before the call
leaves for Ollama or Gemini. The slug is from the first version of this stub, a
Go plugin for Bifrost. agentgateway took Bifrost's place
(ADR 0065) and has this guard built in, so no plugin, image or second service
is needed.

This ticket does patterns only (operator, 2026-12-17). The decision-model
questions stay in `openobserve-moderation-judge`, which measures them first.
The prototype `.okf/prototypes/content-moderation-with-a-decision-model` also
found that patterns suit secrets better than the model does.

One block in `deployments/applications/services/agentgateway/gateway.yaml`,
`llm.policies.guardrails`, covers every model, the ones the daily sync adds
included. It holds one request guard:

- **Action `mask`.** An agent sends its whole history with each call, so
  `reject` would refuse every later call of a session that once held a key. Its
  default 403 also takes a healthy provider key out of use.
- **Scope** `systemPrompt`, `messages`, `toolOutput` and `toolInput`. The
  default leaves out `toolInput`, the arguments of earlier tool calls.
- **Twelve patterns**: private key blocks, JWTs, and the tokens of Vault,
  GitHub, AWS, Google, Anthropic and OpenAI, Slack, Tailscale and Telegram,
  plus Dutch IBANs and a BSN that follows the word BSN. Use the expressions
  in `patterns.json` of `spike:bifrost-guard-plugin/7`, not the older sets in
  spikes 3 and 5. Google documents no format for the Gemini keys it issues
  since 28 May 2026. The `AQ.` prefix comes from its developer forum, so check
  it against the shape of the cluster's own key while building.

Chat completions and responses carry tool arguments as JSON in a string, which
sets two rules for any pattern. It may not match a double quote, because a
match across one breaks the JSON. It may not start with `\b`, because a newline
before a key is then a backslash and an `n`, and no word boundary follows.

A span attribute says when a call was masked, so the operator can find it in
OpenObserve. The gateway never names the pattern that hit. One guard per
pattern would show it by position in the list, which is not worth twelve
guards.

Left out on purpose:

- **Card numbers.** The built-in rule checks Luhn, but one in ten microsecond
  timestamps passes it, and OpenObserve writes its times that way. A custom
  pattern cannot run a checksum. A webhook guard could, but it cannot see tool
  output or tool arguments.
- **Email addresses, phone numbers and bare nine-digit numbers.** Agents need
  them, or they hit too much.
- **Replies.** The model no longer receives these secrets, so it cannot repeat
  them. A streamed reply is never masked in 1.8.1.
- **The trace.** The span still holds the raw prompt. `alloy-genai-redaction`
  covers that copy and still describes Bifrost's spans.

Known gaps, for the docs: the guard skips signed thinking blocks, the
`reasoning` and `reasoning_content` fields of a chat message, tool
descriptions, embeddings, rerank, decisions (all that Typesafe serves), token
counts and passthrough routes. It also misses a BSN in its own JSON field, such
as `{"bsn": "123456782"}`, a BSN on the line after its label, written with dots
or after a label such as `bsn_number`, an IBAN in lower case, an AWS secret key
without its `secret_access_key` label or in its own JSON field, and a private
key cut off before its last line. Up to two digits of a Telegram bot id stay
visible. When one of several text parts in a message is masked, the gateway
joins the parts into one. The guard catches accidents. A caller can get around
it on purpose.

Outcome: a chat call with an invented Vault token in a message, a tool result
and a tool argument reaches the provider with `<masked>` in all three places,
and a clean call reaches it unchanged.

## Problems

- P1: A secret or Dutch bank or citizen number in a prompt goes to the model provider as it is.
- P2: Nothing shows the operator that a prompt held one.

## Goals

- G1: No text that one of the twelve patterns matches reaches a provider in the system prompt, messages, tool output or tool arguments of a chat, messages or responses call, outside the known gaps.
- G2: The operator can find the calls the guard changed.

## Outcomes

### O1: A chat call reaches the provider with each listed secret replaced and the other words unchanged
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/agentgateway/gateway.yaml`, `cli/tests/test_agentgateway.py`, `docs/reference/llm-gateway.md`, `.okf/components/agentgateway.md`
- checked by: a test that runs the rendered patterns over invented values, each also after an escaped newline and tab in JSON text, and over near misses such as timestamps, commit hashes, `$VAULT_TOKEN` and `task-or-` names, a test that masked JSON arguments still parse, and the script of `spike:bifrost-guard-plugin/7` run with the rendered guard on the real image
- seen by: calling code

### O2: The trace of a masked call says so
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `deployments/applications/services/agentgateway/gateway.yaml`
- checked by: one masked and one clean call after the deploy, looked up in OpenObserve
- seen by: operator

## Could invalidate this plan

- The stock image may not mask every place a secret can sit, or may break tool
  arguments. Settled: it covers the four scopes on the three APIs
  (`spike:bifrost-guard-plugin/1`). The patterns of spike 3 missed a key after
  an escaped newline (fixed in `spike:bifrost-guard-plugin/5`), and those of
  spike 5 missed newer Google keys and AWS secret keys. The final set masked
  every format after twelve separators, broke no JSON and changed no other text
  (`spike:bifrost-guard-plugin/7`).
- The patterns may hit ordinary text often enough to spoil answers. Settled:
  the final set hit nothing in the 214 real prompts and replies of
  `spike:bifrost-guard-plugin/2`, and close to nothing in live traffic (both in
  `spike:bifrost-guard-plugin/8`).
- An agent may need a key it has read, for example to pass it to a command. It
  would then write `<masked>` and the command would fail. Settled by a count
  with the final set (`spike:bifrost-guard-plugin/8`): in about 2,100 stored tool
  calls from 12 to 17 December 2026 no argument matched, and one result did, a
  JWT. Of the whole prompts, none of Claude Code's 731 matched (10 to 13
  December), 4 of Hermes's 2,488 did, all four with the same JWT, and 2 of
  OpenViking's 4,042. So the guard starts as `mask`. Claude Code's sample is
  short, so a new habit there could still change this.
