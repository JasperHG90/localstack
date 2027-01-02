---
type: component
title: agentgateway, the LLM gateway
description: "How agentgateway runs on radxa behind the edge: one name for every caller, one YAML file, callers known by Vault identity tokens that a sidecar adds, virtual keys for the rest, a daily model-list sync, and the traps measured while building it."
tags: [agentgateway, llm, gateway, vault, oidc, virtual-keys]
generated:
  by: claude-opus/5.5
  at: 2026-12-16
stale_after: 2027-06-16T00:00:00Z
sources:
  - resource: deployments/applications/services/agentgateway.hcl
  - resource: deployments/applications/services/agentgateway
  - resource: deployments/applications/services.tf
  - resource: deployments/applications/variables.tf
  - resource: deployments/infrastructure/oidc.tf
  - resource: deployments/infrastructure/machine_roles.tf
---

# agentgateway, the LLM gateway

agentgateway 1.8.1 (free build) is the one endpoint the cluster's agents call
for chat, embeddings and rerank. It runs as job `agentgateway` on
[radxa-dragon-q6a](/nodes/radxa-dragon-q6a.md), host networking, port 8090 for
the API and the UI, 8091 for metrics and 8092 for readiness. It replaced Bifrost
([the plan](/proposals/replace-bifrost-with-agentgateway.md)). What a user
needs, with every address and caller, is in
[the LLM gateway reference](../../docs/reference/llm-gateway.md).

## The pieces

| Piece | Where |
|---|---|
| Jobspec | `deployments/applications/services/agentgateway.hcl` |
| Gateway config, with no models in it | `services/agentgateway/gateway.yaml` |
| Providers, and the script that asks them for models | `services/agentgateway/providers.yaml`, `model_sync.py` |
| The sidecar's config | `services/agentgateway/token_proxy.yaml` |
| Who may use which models | `agentgateway_callers`, `agentgateway_virtual_keys` in the applications root's `variables.tf` |
| Vault token roles and the UI's client | `vault_identity_oidc_role.agentgateway`, `vault_identity_oidc_client.agentgateway` in the infrastructure root's `oidc.tf` |
| Who may read each token | `vault_policy.agentgateway_token`, `vault_jwt_auth_backend_role.agentgateway_caller` in `machine_roles.tf` |
| The name | `local.agentgateway_domain` in `services.tf`, and its HAProxy route in the infrastructure root |
| Provider keys | `default/agentgateway/providers/*`, which the shared Nomad role lets the job read |

## One address

Every caller uses `https://agentgateway.lab.orangecluster.nl`: jobs, GitHub
workflows and laptops alike. HAProxy on firebat ends TLS there and dials 8090 on
radxa. The firewall admits only HAProxy to 8090, so no other node can skip
the name. Prometheus reads 8091 directly.

The gateway tries a call up to three times at 120 seconds each, so its HAProxy
backend waits 600 seconds where the others wait 300.

## How a caller signs in

Vault mints an identity token whose audience is `agentgateway` and whose
`gateway_caller` claim names the caller. The claim is a literal in the role,
so a caller cannot choose it. The gateway checks the signature against Vault's
public keys, then looks the name up in `agentgateway_callers`.

Hermes, OpenViking, OpenObserve and llm-guard never see a token. Each has an
`llm-token-proxy` task: the same agentgateway image, on loopback, adding the
token Nomad writes to a file and calling the gateway's name over TLS, with the
certificate checked. A refresh changes the file and restarts nothing.
Putting the token in the job's environment would restart the job at every
refresh. The Vault role is bound to that task's name, so the job's main task
cannot mint the token.

Virtual keys are for a client that cannot send a Vault token: `leo`,
`local-dev` for apps in development on a person's machine, and `hermes-approvals`, because
[Hermes's check of risky commands](/components/hermes.md) takes HTTPS only.

## The prompt guard

`llm.policies.guardrails` sends every chat prompt to
[llm-guard](/components/llm-guard.md) on radxa's loopback before the model gets
it. It records what the guard would block (`audit`) and lets the call through,
also when the guard does not answer (`failOpen`). Both are set because the
gateway's defaults are the opposite. Each chat call waits for the answer, up to 3
seconds. The gateway asks again on every retry of a call, so llm-guard keeps its
answers for a while.

## The cluster maintainer over A2A

Three routes lead off the cluster, to the [RISC-V
board](/nodes/orange-pi-rv2.md) at `192.168.2.48`: `/a2a/cluster-maintainer` to
port 8080, `/a2a/cluster-diagnostician` to 8081 and `/a2a/cluster-analyst` to
8082, which only `operator` may use. `gateway.yaml` makes them from
`cluster_maintainer_routes`, with the rules of the Hermes route below. The
gateway swaps the caller's Vault token for a token per caller and agent
(`random_id.cluster_maintainer_a2a`), so an agent knows who asks and cannot use
what it is shown at the other agent. The orchestrator's route lets in every
caller, and shows it the token of `agent` for one without an entry
(spike:message-the-maintainer/1). The hop to the board is plain HTTP on the LAN.
The board accepts connections from radxa and, for `/metrics`, from Prometheus's
node.

## Hermes over A2A

The `hermes-a2a` route in `gateway.yaml` lets other agents send Hermes tasks at
`/a2a/hermes`. It checks the same Vault tokens as a model call, then the caller's
name against `hermes_a2a_callers`. Hermes runs on the MacBook, and
its ssh tunnel listens on radxa's loopback, port 9900
([the tunnel](/components/hermes.md#the-tunnel)). It knows only its own static tokens. Terraform makes one per caller and the
route swaps it in for the Vault token, so no caller holds one.

Hermes answers `ListTasks` with every caller's tasks, so the route passes five
methods by name and refuses the rest. What was tried against the real images is
in `.loop/spikes/hermes-a2a-agentgateway/1`.

The route `hermes-maintainer-report` passes `POST /webhooks/cluster-maintainer`
on to Hermes's webhook, port 8644, and checks no token: Hermes checks the
signature. It matches the exact path, because Hermes serves more on that port.
`hermes-diagnosis-report` does the same for the diagnostician, at
`/webhooks/cluster-diagnostician`, and `hermes-trace-report` for the analyst, at
`/webhooks/cluster-analyst`.

`hermes-github-triage` passes GitHub's issue events on, at
`/webhooks/github-triage`. They come from the workflow `hermes-event.yaml`, which
joins the tailnet first
([ADR 0087](/decisions/0087-github-s-events-reach-hermes-through-lab-auth-and-one-shared-workflow.md)).

## Models

agentgateway does not discover models. The `models` prestart task and the
`model-sync` sidecar ask each provider in `providers.yaml` for `GET /models`,
add context sizes from Ollama's own API, and write the config the gateway
reloads by itself. A provider that does not answer keeps its last list, and it
alone is asked again every 15 minutes. The group's disk is sticky, so the lists
outlive a redeploy. The gateway does not start until it has Ollama's models. A model
Ollama adds is open to every caller allowed `ollama/`.

## Monitoring

Prometheus scrapes 8091. The `agentgateway` dashboard and four alerts in
`openobserve/alerts/cluster-health.json` read it. Traces go to the node's own
Alloy on `127.0.0.1:4319`. Alloy needed no new rule: agentgateway puts the LLM
fields on one span per call. The span carries
the caller as `gateway.caller`, the field OpenObserve's agent mapping reads.

## The secret guard

The first of the two request guards in `gateway.yaml` holds twelve patterns. It
runs before llm-guard, which so gets the masked text. What it masks and misses is in
[the reference](../../docs/reference/llm-gateway.md#masked-secrets).

- **It masks and does not reject.** An agent sends its whole history with each
  call, so one leaked key would get every later call of that session refused. The
  default 403 of `reject` also took a healthy Ollama key out of use.
- **`toolInput` is named in the scope**, because the default leaves out tool
  arguments.
- **A pattern must not match a double quote or start with `\b`.** Chat and
  responses calls carry tool arguments as JSON in a string. A match across a
  quote breaks that JSON. A newline in it is a backslash and an `n`, so a key on
  a new line is at no word boundary.
- **Google's `AQ.` keys are a guess.** Its docs give no format for the keys made
  since 28 May 2026. The prefix comes from its developer forum. The cluster's
  own key was checked on 2026-12-17: it is the older `AIza` kind and matches.
  Check again when it is replaced.
- **No card numbers.** The built-in rule took one in ten microsecond timestamps
  for a card, and OpenObserve writes its times that way.
- **The span keeps the raw prompt.** `gateway.masked` on the span says only that
  the provider got a masked one.
- **A decision call is masked on the span only.** Guardrails skip
  `/v1/systemone`, so the model gets the raw text. The tracing expression in
  `gateway.yaml` repeats the twelve patterns for `state` and `questions`, and
  `cli/tests/test_agentgateway.py` fails when the two lists differ.

In stored traffic of 8 to 17 December 2026 the patterns matched no tool
argument, so no agent was seen passing on a key it had read. The runs are in
`.loop/spikes/bifrost-guard-plugin/`, the final patterns in 7 and the count in
8.

## Traps

- **Both credential checks are permissive.** The gateway needs that to take a
  token or a key on one header. The rule `has(jwt.gateway_caller) ||
  has(apiKey.name)` is what refuses a call with neither.
- **The model rule reads `llm.requestModel`, never the body.** Some routes name
  the model in the path, such as `/model/<name>/invoke`, and the gateway takes
  that one. A rule on the body let a caller name an allowed model and get
  another. Only `GET /v1/models` skips the rule, because a GET with a body
  reaches a provider too. Both were seen on the real image, and closed.
- **A sidecar asks for no credential.** Any process on the node can call
  `:8094` as openviking or `:8095` as llm-guard on radxa, and `:8093` as hermes on the
  MacBook, so the caller name in a trace says which port was used. Hermes's sidecar is the
  Python `ov-auth-proxy`, because agentgateway has no build for an Intel Mac.
- **It ends when it cannot read Vault's keys at start.** The `restart` block keeps
  trying every 20 seconds or so. Once running, it does not need Vault.
- **radxa is full on paper.** On 2026-12-21 Nomad had 66 MB left to reserve
  there, while 3.8 GB was free. llm-guard and its sidecar took 56 of the 66.
  driftwatch needs 384 MB, so it no longer fits. Prometheus has the real figure
  as `nomad_client_unallocated_memory`.
- **Trace batching can kill it.** A span holds the whole prompt, and the
  default batch of 512 spans used up 160 MB. `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` is
  1 for that reason.
- **Memory follows prompt size times parallel calls.** Six parallel 3 MB calls
  peaked at 218 MiB, and twelve of 4 MB passed 512 MB. The busiest week measured
  had six at once.
- **A dead provider key is silent.** The gateway retries on the other key and
  counts only the final answer. `AgentgatewayOllamaKeyIdle` finds it by the
  answers that key stopped giving.
- **Alloy refuses a message over 4 MB**, so the trace of a larger call is lost.
  The call itself is not.
- **A listed model is not an allowed model.** `GET /v1/models` shows every
  model to every token caller.
- **The UI's Analytics and Logs pages read Postgres**, database `agentgateway`
  on firebat, with a login Vault mints per lease. A row holds the caller, model,
  tokens and times, never the prompt, which is in OpenObserve. The gateway has
  no setting that deletes old rows. Tested on 2026-12-16: with Postgres down,
  model calls go on and the rows are written later, but the gateway does not
  start.
- **The admin port is off.** It has no login and shows the config.
- **`${...}` in `model_sync.py` would be filled in by Nomad**, because the
  script is a template in the jobspec. A test refuses it.
- **Two nodes must be up for a model call**: firebat for the name and
  radxa for the gateway. Restarting HAProxy cuts the calls in flight.
- **HAProxy to radxa is plain HTTP**, token included, as for every service
  behind the edge. A token lasts one day.
- **The Mac's LLM server admits one address**, radxa's. Moving the gateway to
  another node cuts off `local/` until that rule changes too
  ([oMLX](/components/omlx-local-llm.md)).

## Checks

`cli/tests/test_agentgateway.py` compares the callers in both roots and pins the
sidecar's loopback address, the one name and the firewall behind it, the edge's
timeout, the ports and the callback URL, and runs the guard's patterns over
invented secrets and ordinary text. `cli/tests/test_hermes_a2a.py` pins the
route to Hermes.
`cli/tests/test_agentgateway_model_sync.py` runs the sync script. The behavior
of the real image is in
[the prototype](/prototypes/agentgateway-workload-tokens-model-data-and-tool-calls/README.md).
