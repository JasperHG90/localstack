---
description: "agentgateway, the lab's LLM gateway: its addresses, providers, who may call it with which models, and how a caller signs in."
stale_after: 2027-03-16
sources:
  - resource: deployments/applications/services/agentgateway.hcl
  - resource: deployments/applications/services/agentgateway
  - resource: deployments/applications/variables.tf
  - resource: deployments/infrastructure/oidc.tf
---

# LLM gateway (agentgateway)

agentgateway takes every model call in the lab, checks who is calling, and
sends the call to the right provider. It runs on radxa-dragon-q6a, behind
the HAProxy edge. Jobs, GitHub workflows and laptops all call the same name.

## Addresses

| Address | What it serves |
|---|---|
| `https://agentgateway.lab.orangecluster.nl/v1` | OpenAI's API: chat, responses, embeddings, rerank and `GET /v1/models` |
| `https://agentgateway.lab.orangecluster.nl/anthropic` | Anthropic's API, for Claude Code |
| `https://agentgateway.lab.orangecluster.nl/typesafe` | Typesafe's decision API |
| `https://agentgateway.lab.orangecluster.nl/a2a/hermes` | [Hermes, for other agents](#hermes-over-a2a) |
| `https://agentgateway.lab.orangecluster.nl/ui/` | the UI, read-only. Sign in through Vault as a member of `developer` or `admin` |
| `192.168.2.50:8091/metrics` | metrics, for Prometheus only |

The node's own port 8090 is open to HAProxy's node only.

## Providers

A model's name starts with its provider.

| Prefix | Provider | Model list |
|---|---|---|
| `ollama/` | Ollama Cloud, over two keys | asked for once a day |
| `embark/` | embeddings and rerank on the Jetson | asked for once a day |
| `local/` | the LLM server on the LAN | asked for once a day |
| `gemini/` | Gemini | any name Gemini serves |
| `typesafe/` | Typesafe | any name Typesafe serves |

The `model-sync` task reads `services/agentgateway/providers.yaml`, asks each
provider for its models every day and gives the gateway the result. A model
Ollama Cloud adds is callable within a day by every caller that may use
`ollama/`. When a provider does not answer, the last list found is kept and that
provider is asked again every 15 minutes.

## Signing in

A caller sends one credential in `Authorization: Bearer`, `x-api-key` or
`x-goog-api-key`. A call with no valid credential, or for a model
its caller may not use, gets a 403.

| Credential | Made by | Lasts | Used by |
|---|---|---|---|
| Vault identity token | `vault read identity/oidc/token/agentgateway-<caller>` | one day, or one hour in GitHub workflows | everything that can reach Vault |
| Virtual key | `agentgateway_virtual_keys` in `deployments/applications/variables.tf` | until it is removed | clients that cannot |

Jobs do not handle tokens. Each one has an `llm-token-proxy` sidecar on
loopback, which drops any key the job sent, adds the token Nomad keeps fresh and
calls `agentgateway.lab.orangecluster.nl`:

| Job | Sidecar address |
|---|---|
| hermes | `127.0.0.1:8093` |
| openviking | `127.0.0.1:8094` |
| openobserve | `127.0.0.1:18080` |

## Callers

| Caller | Signs in with | Models |
|---|---|---|
| `hermes` | token | `embark/`, `gemini/`, `local/`, `ollama/` |
| `openviking` | token | `embark/`, `ollama/` |
| `openobserve` | token | `ollama/` |
| `localstack-claude`, this repository's Claude workflow | token | `ollama/deepseek-v4.1-flash` |
| `kmctl-knowledge-audit` and `kmctl-release`, two of kmctl's workflows | token | `ollama/deepseek-v4.1-flash` |
| `operator`, a person's machine | token | all five |
| `leo` | virtual key | `local/`, `ollama/` |

Token callers are in `agentgateway_callers` in
`deployments/applications/variables.tf`. The infrastructure root makes the
Vault role for each, from `vault_agentgateway_jobs` and from `vault_ci_callers`
entries with `agentgateway = true`. `cli/tests/test_agentgateway.py` fails when
the two roots name different callers.

## Hermes over A2A

Other agents send Hermes tasks at `/a2a/hermes`, in A2A v1.0 over JSON-RPC. The
steps are in
[How to send Hermes a task from another agent](../how-to/send-hermes-a-task-from-another-agent.md).

| Request | Answer |
|---|---|
| `GET /a2a/hermes/.well-known/agent-card.json` | Hermes's card |
| `SendMessage`, `SendStreamingMessage`, `GetTask`, `CancelTask`, `SubscribeToTask` | passed to Hermes |
| any other method, `ListTasks` included | 403 |
| no valid Vault token (a virtual key does not work here) | 401 |
| a valid token of a caller not in the list | 403 |

The list is `hermes_a2a_callers` in `deployments/applications/variables.tf`, and
holds `operator`. A new name must also be in `agentgateway_callers`, which
[Callers](#callers) describes. Applying a change restarts Hermes and
agentgateway.

A caller gets the tools and the saved memory of the operator's Telegram chat, so
list only agents the operator runs. `SendMessage` waits up to 570 seconds for the
reply. Hermes takes five messages per conversation and replaces email addresses in
its replies with `[redacted-email]`.

## Logs and analytics

The Analytics and Logs pages at `https://agentgateway.lab.orangecluster.nl/ui/`
show each call's caller, model, tokens, time and status. The caller is the
**User** filter. Prompts and replies are in OpenObserve's LLM section.

## Limits

- A provider has 120 seconds to answer each attempt, and a failed call is
  tried twice more. The edge waits up to 600 seconds for the first byte.
- A request body may be 32 MiB.
- `GET /v1/models` lists every model to every token caller, also those it may
  not use.
