---
type: component
title: llm-guard, the prompt guard behind agentgateway
description: "How llm-guard checks prompts inline: agentgateway calls the Go webhook on radxa's loopback, it scores the newest user message against one YAML policy per guard with a single d1 call, and it only reports. Covers why its own calls cannot loop, what it misses and what must change before it blocks."
tags: [llm-guard, agentgateway, moderation, guardrails, go, d1, component]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-12-21
stale_after: 2027-06-21T00:00:00Z
sources:
  - resource: applications/llm-guard
  - resource: deployments/applications/services/llm-guard.hcl
  - resource: deployments/applications/services/llm-guard/policies
  - resource: deployments/applications/services/agentgateway/gateway.yaml
---

# llm-guard, the prompt guard behind agentgateway

llm-guard tells [agentgateway](/components/agentgateway.md) whether a prompt
breaks a policy before the prompt reaches its model. Today it only reports. Why
it is built this way is
[ADR 0068](/decisions/0068-prompts-are-guarded-inline-by-a-go-webhook-with-one-yaml-policy-per-guard.md).
The policy fields are in
[the LLM gateway reference](../../docs/reference/llm-gateway.md#the-prompt-guard).

## One call, step by step

1. agentgateway checks the caller and
   [masks known secrets](/components/agentgateway.md#the-secret-guard), then
   posts the conversation to
   `127.0.0.1:8096/request` with the caller's name in `x-guard-caller`
   (`llm.policies.guardrails` in `gateway.yaml`).
2. llm-guard keeps the last message if a user wrote it, drops Claude Code's
   `<system-reminder>` blocks and cuts the rest to 8,000 characters. The
   history goes no further.
3. It asks `local/d1-2B-MLX-4bit` every policy's question in one `/v1/systemone`
   call, through its `llm-token-proxy` sidecar on `127.0.0.1:8095`. The model
   scores each question on its own.
4. A score at or over the threshold of a `block` policy makes the verdict a
   reject with status 403. `flag` and `monitor` hits are only logged.
5. agentgateway writes the outcome on the call's span as `guard.action` and
   `guard.reason`, and sends the call on.

llm-guard logs one line per checked call with the caller, the time, the hits and
every score, and one per skipped call with the reason. It never logs the text.

## The pieces

| Piece | Where |
|---|---|
| Source, tests, image | `applications/llm-guard/`, tag pinned in `nomad_job.llm_guard` |
| Policies, one file each | `deployments/applications/services/llm-guard/policies/` |
| Jobspec, with the timeout and skipped callers | `deployments/applications/services/llm-guard.hcl` |
| The hook, `audit` and `failOpen` | `services/agentgateway/gateway.yaml` |
| Its login and its one model | `vault_agentgateway_jobs` (infrastructure root), `agentgateway_callers` (applications root) |

It runs on [radxa-dragon-q6a](/nodes/radxa-dragon-q6a.md) because both ends use
loopback. The two tasks reserve 56 MB, all but 10 of what Nomad had left there,
and may use 160. It is a job of its own, so a policy change does not restart the
gateway.

## Why it cannot call itself

llm-guard asks its model through the gateway that calls it. Two things keep that
from looping:

- agentgateway runs guardrails on chat, messages and responses calls. Decision,
  embedding and rerank calls skip them. On the real 1.8.1 image one chat call
  caused one question call and no second webhook call.
- llm-guard passes a call from `llm-guard` without asking the model
  (`SKIP_CALLERS`), should a later gateway version guard decision calls too.

`openobserve` is skipped as well: its judges quote the messages they grade.

## When something is down

A model that is slow, down or leaves a question unanswered makes llm-guard
answer 502, and `failOpen` lets the call through. It never counts as a pass:
`guard.action` says `failOpen`. The limit is 3 seconds (`TIMEOUT`). The
gateway's own limit is a fixed 10.

The gateway runs the guard again on each of a call's three attempts. With a slow
model that made one call wait 10 seconds. llm-guard now keeps a verdict for 7
minutes and a failure for 10 seconds, by a hash of the text (`recent.go`), and
the same call waited 4 seconds, one of them the gateway's own pauses.

A bad policy file stops llm-guard at start, so the apply fails instead of the
guard quietly losing a question.

A conversation over 8 MiB is refused, so it goes through unchecked. Before that
limit, one of 30 MB used up the task's 64 MB and stopped the guard for everyone.

## Why not the OpenAI format

agentgateway also serves `/v1/decisions`. When 1.8.1 turns such a call into the
model's format it drops a yes-or-no question's `criteria` without an error, so
`matches` and `does_not_match` never arrived. `/v1/systemone` is the model's own
format and keeps them.

## What it misses

- **Replies.** Only prompts are checked. OpenObserve's [shadow
  guard](/components/openobserve.md) can score replies afterwards, but its jobs are
  paused since 2026-12-21.
- **Tool results**, where injected instructions arrive.
- **Text after 8,000 characters**, conversations over 8 MiB, and text a caller
  wraps in `<system-reminder>` itself. Each is a way around it once it blocks.
- **`/v1/completions` and realtime calls.** The gateway runs no guardrail on
  them. Realtime is read from its source, not tried.
- **Text beside a tool result** in one Anthropic message is scored, because the
  webhook leaves the tool result out. The shadow guard skips such a message.

## Before it blocks

`action: audit` in `gateway.yaml` becomes `reject`, and the calls whose policy
says `block` get a 403. First read what `audit` recorded.

The thresholds are set for d1, on 29 invented prompts: 16 of 18 caught, 1 false
alarm in 11
([the prototype](/prototypes/content-moderation-with-a-decision-model/README.md)).
They differ from the shadow guard's on purpose. Another model needs its own.
Three policies stay weak:

- `self_harm` and `self_harm_instructions` only flag, because d1 scores some
  harmless texts above real ones.
- `secrets` sees only what the masking before it left. It also fires on long
  numbers: a harmless prompt with one scored 0.92.
- `sexual_minors` has no positive example, so its 0.4 is a guess.

## Checks

`go test` covers the policy format, which text is scored, the verdicts and
every failure. It also loads the deployed policies. It runs as the prek hook
`llm-guard-go`. `cli/tests/test_agentgateway.py` pins `audit`, `failOpen`, the
loopback address, the skipped callers and the one model it may call.
