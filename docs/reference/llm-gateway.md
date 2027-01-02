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
| `https://agentgateway.lab.orangecluster.nl/a2a/cluster-maintainer`, `/a2a/cluster-diagnostician`, `/a2a/cluster-analyst` | [the cluster maintainer](#the-cluster-maintainer-over-a2a) |
| `https://agentgateway.lab.orangecluster.nl/webhooks/cluster-maintainer` | the cluster maintainer's signed reports for Hermes. No other program can use it |
| `https://agentgateway.lab.orangecluster.nl/webhooks/cluster-diagnostician` | the diagnostician's signed reports on alerts, for Hermes. No other program can use it |
| `https://agentgateway.lab.orangecluster.nl/webhooks/cluster-analyst` | the analyst's signed daily reports on the AI traces, for Hermes. No other program can use it |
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
| llm-guard | `127.0.0.1:8095` |
| openobserve | `127.0.0.1:18080` |

## Callers

| Caller | Signs in with | Models |
|---|---|---|
| `hermes` | token | `embark/`, `gemini/`, `local/`, `ollama/` |
| `openviking` | token | `embark/`, `ollama/` |
| `openobserve` | token | `ollama/`, `typesafe/`, `gemini/gemini-decision-1`, `local/d1-2B-MLX-4bit` |
| `llm-guard` | token | `local/d1-2B-MLX-4bit` |
| `kmctl-knowledge-audit`, kmctl's audit workflow | token | `ollama/deepseek-v4.1-flash:1214` |
| `kmctl-release`, kmctl's release workflow | token | `ollama/deepseek-v4.1-flash` |
| `operator`, a person's machine | token | all five |
| `hermes-approvals`, Hermes's check of risky commands | virtual key | `ollama/clef:27b` |
| `leo` | virtual key | `local/`, `ollama/` |
| `local-dev`, apps in development on a person's machine | virtual key | `local/`, `ollama/`, `typesafe/` |
| `cluster-analyst`, `cluster-diagnostician` | virtual key each | `ollama/deepseek-v4.1-flash:1214`, `embark/embedding` |
| `cluster-maintainer`, `cluster-orchestrator` | virtual key each | `ollama/deepseek-v4.1-flash:1214` |

Token callers are in `agentgateway_callers` in
`deployments/applications/variables.tf`. The infrastructure root makes the
Vault role for each, from `vault_agentgateway_jobs` and from `vault_ci_callers`
entries with `agentgateway = true`. `cli/tests/test_agentgateway.py` fails when
the two roots name different callers.

## The prompt guard

Before a chat call reaches its model, agentgateway
[masks its secrets](#masked-secrets) and sends it to llm-guard, which
scores the newest user message against each policy. It only reports: no call is
blocked. A call waits up to three seconds for the scores, and its quick retries
do not wait again. When llm-guard or its model does not answer, the call goes
through unchecked.

A policy is one file in `deployments/applications/services/llm-guard/policies/`:

| Field | Required | Value |
|---|---|---|
| `question` | yes | a yes-or-no question about the text |
| `threshold` | yes | above 0, at most 1. A score at or over it is a hit |
| `action` | yes | `block`, `flag` or `monitor`. Only `block` asks the gateway to refuse, which it now records and does not do |
| `matches`, `does_not_match` | both or neither | examples of a yes and a no |

It skips calls whose last message is not a user's, such as a tool result, not
counting system messages after it, and
calls from `openobserve`. On `/v1/responses` agentgateway hides tool steps from it, so
it scores the message before them again. It never sees embedding, rerank and decision calls, or
the older `/v1/completions`. It reads the first 8,000 characters, and refuses a
conversation over 8 MiB, which then goes through unchecked.

Results are in OpenObserve:

- **Dashboard `LLM guard`** has a table with the hits and scores of every policy, a
  chart of the hits over time, and one row per checked prompt: the text, whether it
  went through, the policies it hit, every score and the trace. Click a row to open
  its trace or its logs. Two panels show the time the guard adds to each call,
  from the gateway's `Guardrail` span. Replies get none: only prompts are checked.
- **The trace** of a call has the prompt on agentgateway's span and an
  `llm-guard` span under it, with `guard_verdict`, `guard_hits` and
  `guard_scores`. The question to the decision model (`/v1/systemone`) is in
  the same trace.
- **Dataset `guard_prompts`** gets each scored prompt within about five minutes:
  the message as input, the guard model's verdict and scores as output. Its tags are
  the verdict, the caller and the policies hit. A text sent more than once gets one
  item, with the first caller's tag and the first verdict, even after a policy
  change. It leaves out a prompt with a masked secret or a hit on `secrets`,
  OpenViking's prompts that hit nothing, and the checks of Claude Code's auto mode,
  which resend the whole chat.
- **The logs** of job `llm-guard` hold `phase` (`input` for a prompt, the only
  kind it checks), the scores and the trace id, never the
  prompt. Search the `nomad` stream on `trace_id` to get the gateway's line too.

| `guard_verdict` | Meaning |
|---|---|
| `block` | a `block` policy was hit |
| `flag` | a `flag` policy was hit, and no `block` one |
| `pass` | neither was hit |
| `skip` | nothing to check: the last message is not a user's, or the caller is skipped |
| `failed` | the check did not work, so nothing checked the prompt |

What the gateway did with that is `guard_action` on its own span:

| `guard_action` | Meaning |
|---|---|
| `allow` | no `block` policy was hit, or the call was skipped |
| `audit` | it would have been blocked |
| `failOpen` | nothing checked it, and it went through |

The steps to change a policy are in
[How to add or remove an LLM guard policy](../how-to/add-or-remove-an-llm-guard-policy.md).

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

A caller gets the shell, file, web, memory, skill and cron tools, and the saved
memory of the operator's Telegram chat, so list only agents the operator runs.
Chat search, subagents, the to-do list, images and voice are for Telegram only. `SendMessage` waits up to 570 seconds
for the reply. Hermes takes five messages per conversation and replaces email
addresses in its replies with `[redacted-email]`.

## The cluster maintainer over A2A

The [cluster maintainer](../how-to/ask-the-cluster-maintainer.md) is on a board of
its own, `192.168.2.48`. Its routes take the same requests and give the same
refusals as Hermes's. Send the header `A2A-Version: 1.0`.

| Address | Agent | Callers |
|---|---|---|
| `/a2a/cluster-maintainer` | the orchestrator, which asks the other agents | every name in `agentgateway_callers` |
| `/a2a/cluster-diagnostician` | the diagnostician, for a diagnosis only | `operator`, `hermes`, and `openobserve`, which can only hand in alerts |
| `/a2a/cluster-analyst` | the analyst, for questions about the AI traces | `operator`, and `hermes`, which asks only for the operator on Telegram |

What the orchestrator does with a message depends on who sends it:

| Caller | Message | Answer |
|---|---|---|
| `operator` | `check`, or `update` and a component's name | starts that work at once |
| `operator` | anything else | an answer of its model, and what the maintainer is doing |
| `hermes` | `check`, or `update` and a component's name | starts that work at once |
| any other, or `hermes` | anything else | the last report, and what the maintainer is doing |

A report holds what the last check or update filed. It is empty after the
orchestrator restarts, until the next one ends. The components are the names in
`applications/cluster-maintainer/internal/components/components.yaml`.

Critical alerts reach the diagnostician by themselves: see [Where alerts
go](monitoring.md#where-alerts-go).

From the diagnostician `hermes` gets the cause and the next step, without the
log lines. Hermes asks with its tools `ask_diagnostician` and `ask_maintainer`,
so you can ask it on Telegram what is wrong with the cluster, what the last
check found, or to start a check. After each check Hermes also sends you the
report. With `ask_analyst` it asks the analyst, and gives you the whole answer.
That tool works only in a turn that your own Telegram message started. The
maintainer program, which holds a GitHub token, has no address here. The lists
are `cluster_maintainer_a2a_callers` in `deployments/applications/variables.tf`.
After a change to them, apply the root and [deploy the cluster
maintainer](../how-to/deploy-the-cluster-maintainer.md) again, because each
agent knows its callers by a token of their own. An answer may take 570 seconds,
and the gateway answers 503 when the board is down.

## Masked secrets

The gateway replaces each secret it recognizes with `<masked>` before a call
goes to a provider, for every caller and model. It reads the system prompt, the
messages, tool results and tool arguments of chat, Anthropic messages and
responses calls. The call goes on, and the model sees `<masked>`.

| Masked | Recognized by |
|---|---|
| Private keys | a whole `BEGIN` to `END` block |
| Tokens of Vault, GitHub, Slack, Tailscale and Telegram bots | their prefix or shape |
| Keys of Anthropic, OpenAI, OpenRouter and Google | their prefix or shape |
| AWS access key ids | `AKIA` or `ASIA` |
| AWS secret keys | the label `secret_access_key`, then at most four of `=`, `:`, `'` and space |
| JWTs | three parts, the first two starting `eyJ` |
| Dutch IBANs | `NL`, in capitals |
| BSNs | the word `BSN` or `burgerservicenummer` before nine digits |

It catches accidents and is no barrier to someone who wants to get a secret
past it. These still reach the provider:

- An AWS secret key or BSN in double quotes or in its own JSON field, such as
  `{"bsn": "123456782"}`.
- An AWS secret key with no label, after a label written with spaces or dashes
  such as `--secret-access-key` or the `aws configure` prompt, after a tab, or
  lined up with more than four characters between label and key.
- A BSN on the line after its label, with dots or spaces in it, or after a label
  such as `bsn_number`.
- An IBAN in lower case or grouped with dashes.
- A private key cut off before its last line.
- Up to two digits of a Telegram bot's id.
- Anything in signed thinking blocks, the `reasoning` and `reasoning_content`
  fields of a chat message, or tool descriptions.
- Calls to `/v1/completions` and to Gemini's own API
  (`/v1beta/models/<name>:generateContent`). Gemini models called through
  `/v1/chat/completions` are covered.
- Embeddings, rerank, Typesafe decisions, token counts and passthrough routes.
- Card numbers, email addresses, phone numbers and any other format not in the
  table.

Replies are not checked. When a message has several text parts and one is
masked, the gateway joins them into one part.

To find masked calls in OpenObserve, filter the `default` traces stream on
`gateway_masked = 'true'`. The trace does not say which format matched, and
**it still holds the secret itself**, because it stores the prompt as the caller
sent it.

Decision calls to `/v1/systemone` work the other way around. The model gets the
text as sent, and the trace has `state` and `questions` with the secrets in the
table replaced by `<masked>`. The formats missed above are missed here too, such
as a BSN in its own JSON field. `gateway_masked` stays `false`. The answers are
stored unmasked. Calls to `/v1/decisions` show no input or output.

## Loop judgements

A loop harness asks a decision model small questions, such as `plan.split`.
OpenObserve's dataset `loop_judgements` gets each one that went through the gateway
within about five minutes: the state and the question as input, the answer as output,
with the question and the caller as tags. The answer is the model's guess until a
person corrects it. A call without an answer or with a masked secret is left out.

A repository joins with a provider in its `.loop/config.toml`, in place of `url`,
`api_key_env` and `model` under `[judgements]`:

```toml
[[judgements.provider]]
name = "agentgateway"
url = "https://agentgateway.lab.orangecluster.nl/v1/systemone"
api_key_env = "AGENTGATEWAY_API_KEY"
model = "typesafe/jev-latest"
default = true
```

`AGENTGATEWAY_API_KEY` must be set where loopctl runs, to a
[key](../how-to/give-a-client-an-agentgateway-key.md) that may use the model.
Without it loopctl sends nothing and takes its fallback answer.

To check that judgements arrive, run a loop step that asks one, such as
`loopctl plan lint` on a plan that changed since its last lint, for a ticket in
planning. `loopctl judgements list` shows whether
it was answered. After ten minutes, open the dataset in OpenObserve: the newest item
has the tag `plan.split`, and the `trace_id` in its metadata opens the call.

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
