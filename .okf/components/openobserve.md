---
type: component
title: OpenObserve, the trace and dashboard-metrics store
description: "How OpenObserve Enterprise v1.2.0 runs on orangepi4a in the slot MLflow left: one process in local mode, roles checked against OpenFGA on loopback, data keyless in the openobserve SeaweedFS bucket, metadata on a host volume, its UI routed straight from the edge, with sign-in through Dex and Vault or its root login, a root user from Vault, the ingest-only tokens Alloy sends traces and logs and Prometheus sends metrics with, the dashboards, alerts, gen_ai agent mapping, model prices, tool-call pipeline, model providers and eval objects (score configs, scorers, eval jobs, datasets) pushed from git, the loopback forwarder that provider calls through, the LLM spans agentgateway sends, the session ids from Hermes and Claude Code, and why its AI assistant is off: the o2-ai agent ran out of memory on jetson-orin-nano, and what turning it back on takes. Lists the resources in each root, the firewall callers, how to rotate the token, and the settings that fail quietly."
tags: [openobserve, tracing, observability, seaweedfs, keyless, dex, orangepi4a, openfga, enterprise]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-12-08
stale_after: 2027-01-08
sources:
  - id: openobserve-jobspec
    resource: deployments/applications/services/openobserve.hcl
  - id: openfga-jobspec
    resource: deployments/applications/services/openfga.hcl
  - id: openfga-test
    resource: cli/tests/test_openfga.py
  - id: dex-jobspec
    resource: deployments/applications/services/dex.hcl
  - id: admin-role-script
    resource: scripts/openobserve_push_admin_role.sh
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: app-storage
    resource: deployments/applications/storage.tf
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: infra-oidc
    resource: deployments/infrastructure/oidc.tf
  - id: infra-secrets
    resource: deployments/infrastructure/secrets.tf
  - id: haproxy
    resource: deployments/infrastructure/services/haproxy.hcl
  - id: test
    resource: cli/tests/test_openobserve.py
  - id: alloy-jobspec
    resource: deployments/infrastructure/services/alloy.hcl
  - id: otel-postgres-jobspec
    resource: deployments/applications/services/otel-postgres.hcl
  - id: otel-postgres-config
    resource: deployments/applications/services/otel-postgres/config.yaml
  - id: db-metrics-test
    resource: cli/tests/test_openobserve_db_metrics.py
  - id: mint-script
    resource: scripts/openobserve_mint_ingest_token.sh
  - id: alloy-test
    resource: cli/tests/test_alloy.py
  - id: otel-hostmetrics-jobspec
    resource: deployments/infrastructure/services/otel-hostmetrics.hcl
  - id: otel-hostmetrics-jobspec-config
    resource: deployments/infrastructure/services/otel-hostmetrics/config.yaml
  - id: push-dashboards
    resource: scripts/openobserve_push_dashboards.sh
  - id: push-alerts
    resource: scripts/openobserve_push_alerts.sh
  - id: push-evals
    resource: scripts/openobserve_push_evals.sh
  - id: evals
    resource: deployments/applications/openobserve/evals
  - id: evals-test
    resource: cli/tests/test_openobserve_evals.py
  - id: alerts
    resource: deployments/applications/openobserve/alerts
  - id: dashboards
    resource: deployments/applications/openobserve/dashboards
  - id: prometheus-jobspec
    resource: deployments/infrastructure/services/prometheus.hcl
  - id: prometheus-jobspec-config
    resource: deployments/infrastructure/services/prometheus/prometheus.yml
  - id: dashboards-test
    resource: cli/tests/test_openobserve_dashboards.py
  - id: agentgateway-config
    resource: deployments/applications/services/agentgateway/gateway.yaml
  - id: watcher-jobspec
    resource: deployments/applications/services/openobserve-watcher.hcl
  - id: watcher-script
    resource: deployments/applications/services/openobserve-watcher/check.sh
  - id: watcher-test
    resource: cli/tests/test_openobserve_watcher.py
  - id: dataset-feeder-jobspec
    resource: deployments/applications/services/openobserve-dataset-feeder.hcl
  - id: dataset-feeder-script
    resource: deployments/applications/services/openobserve-dataset-feeder/feed.py
  - id: dataset-feeder-login
    resource: scripts/openobserve_mint_service_login.sh
  - id: dataset-feeder-test
    resource: cli/tests/test_openobserve_dataset_feeder.py
  - id: push-genai-settings
    resource: scripts/openobserve_push_genai_settings.sh
  - id: agent-mapping
    resource: deployments/applications/openobserve/gen_ai/agent_mapping.json
  - id: cross-links
    resource: deployments/applications/openobserve/cross_links.json
  - id: agent-mapping-test
    resource: cli/tests/test_openobserve_agent_mapping.py
  - id: hermes-jobspec
    resource: deployments/applications/services/hermes.hcl
  - id: hermes-jobspec-config
    resource: deployments/applications/services/hermes/config.yaml
  - id: hermes-session-test
    resource: cli/tests/test_hermes_gateway_session.py
  - id: model-pricing
    resource: deployments/applications/openobserve/gen_ai/model_pricing.json
  - id: alloy-jobspec
    resource: deployments/infrastructure/services/alloy.hcl
  - id: alloy-test
    resource: cli/tests/test_alloy.py
  - id: openviking-db-tracing-test
    resource: cli/tests/test_openviking_db_tracing.py
  - id: providers-push
    resource: scripts/openobserve_push_providers.sh
  - id: providers-file
    resource: deployments/applications/openobserve/providers/agentgateway.json
  - id: providers-decisions-file
    resource: deployments/applications/openobserve/providers/agentgateway_decisions.json
  - id: providers-test
    resource: cli/tests/test_openobserve_providers.py
  - id: tool-calls-sql
    resource: deployments/applications/openobserve/gen_ai/tool_calls.sql
  - id: tool-calls-pipeline
    resource: deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json
  - id: tool-calls-test
    resource: cli/tests/test_openobserve_tool_calls.py
---

# OpenObserve, the trace and dashboard-metrics store

OpenObserve v1.2.0, the Enterprise build, is the cluster's store for LLM and
app traces. Enterprise is free under 50 GB of ingest a day, under a
proprietary EULA that requires telemetry
([ADR 0045](/decisions/0045-run-openobserve-enterprise-under-its-free-tier-eula-with-telemetry-on.md)).
It runs with no license key. It took the orangepi4a slot MLflow left
([ADR 0043](/decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md),
[MLflow](/components/mlflow.md)). It is the only trace store: every
producer sends to Alloy, and Alloy sends every span here
([the observability pipeline](/components/observability-pipeline.md)).
It also holds a copy of the metrics its dashboards and alerts query, which
Prometheus remote-writes.

It serves LLM Insights (latency, tokens, cost), Agents and Sessions for spans
with `gen_ai_*` attributes (spike:mlflow-to-openobserve/1). See
[Agents and sessions](#agents-and-sessions).

## agentgateway's LLM spans

[agentgateway](/components/agentgateway.md) sends its spans to Alloy on its own node.
It puts the LLM fields, messages and tool calls on one span per call, in the
shape Bifrost used, so the agent mapping, the Sessions view and `tool_calls.sql`
read old and new spans alike. Its small child spans carry no LLM fields, so each
call counts once and Alloy changes nothing.

## The Databases page

Infra > Databases is filled by OpenViking alone, from the psycopg
instrumentation in its image
([the OpenViking service](/components/openviking-service.md#the-image)).
`ZO_DB_MONITORING_ENABLED` defaults on in v1.2.0, so the jobspec does not set
it. OpenObserve stamps a span with `o2_db_*` columns only when its kind is
CLIENT and the span itself (not its resource) carries `db.system` or
`db.system.name`. SERVER and INTERNAL spans with the same attributes are
refused. `db.statement` or `db.query.text` gives the query row, `db.name` or
`db.namespace` the namespace, and `net.peer.name` or `server.address` the
instance. A rollup folds stamped spans into `_o2_db_stats` every 900 s, and
the page reads that plus a live tail of raw spans
(spike:openobserve-databases-view/1).

No other service can send such spans by config. OpenFGA's Postgres spans are
INTERNAL with no `db.*` attributes, Bifrost's GORM store had no OpenTelemetry
plugin, and embark, the only Redis client, sends no traces.

The Metrics tab is filled by `otel-postgres`
(`deployments/applications/services/otel-postgres.hcl`), one allocation of the
OpenTelemetry Collector contrib image on ubuntu with only the
postgresql receiver, logging in as `otel_postgres` (`pg_monitor` only). Its
config is `deployments/applications/services/otel-postgres/config.yaml`; the
password and Alloy's ingest token reach it as env from Vault. Every 60 s it
sends query samples from `pg_stat_activity` as logs to
`/api/default/v1/logs` with the header `stream-name: _o2_dbm_server`.
OpenObserve stamps them `o2_dbm_kind=activity` on ingest, and Database load
charts them by wait event. No OpenObserve setting is needed. Five metrics fill
the other panels: `postgresql.backends` and `postgresql.connection.max`
(Connections), `postgresql.blks_hit` and `postgresql.blks_read` (Cache hit
ratio) and `postgresql.deadlocks` (Deadlocks)
(spike:openobserve-databases-metrics/2). Top queries from the server need
`pg_stat_statements`, which would mean restarting Postgres, so
`db.server.top_query` is off; Top queries and Slowest calls still come from
the spans. At the 10 s default OpenObserve peaked at 1444 MiB of its 1536 MiB
(spike:openobserve-databases-metrics/3), and at 60 s it peaked at 1395 MiB,
mostly from the 24 h log dashboards opened at the same time
(spike:openobserve-databases-metrics/4). Both are over the 1380 MiB bar with no
OOM kill, and the operator accepted that risk with the interval at 60 s.

The page keys an instance by name, and the receiver and the spans must use the
same one. The host panels match `host_name` against the instance, taken from
the span's `net.peer.name` (spike:openobserve-databases-metrics/1), and the
host metrics say `firebat`, while OpenViking's DSN says `192.168.2.30`. So the
collector's resource processor sets `server.address=firebat` and
`service.instance.id=firebat:5432`, and Alloy's `transform "openobserve"`
rewrites `net.peer.name` (and `server.address` where present) from
`192.168.2.30` to `firebat` on CLIENT spans with `db.system`, on the
OpenObserve leg only. Filter on Database=firebat. Rows rolled up under
`192.168.2.30` before the rename stay until retention drops them. Why a third
collector job is the draft decision record
[Database metrics come from one single-instance collector job](/decisions/0051-database-metrics-come-from-one-single-instance-collector-job.md).

Statements carry placeholders, so OpenObserve holds
table and column names, not document contents. At 2x OpenViking's peak with
the page read every 30 s, OpenObserve peaked about 250 MiB above idle
(spike:openobserve-databases-view/2), and with a day of logs and 24 h log
panels open as well it peaked at 1361 MiB under 1536 MB
(spike:openobserve-databases-view/4).

## Agents and sessions

The LLM section's Agents view groups spans on `gen_ai_agent_name`, and its
Sessions view on `gen_ai_conversation_id`
(spike:llm-traces-sessions-agents/1, /3, /4).

Agents come from OpenObserve's per-org agent mapping, which names the span
fields it reads an agent from at ingest.
`deployments/applications/openobserve/gen_ai/agent_mapping.json` sets
`agent_name_fields` to `["gateway.caller"]`, the field
agentgateway writes the caller's name to, so each caller (hermes, openviking and
the rest) shows as its own agent.
`terraform_data.openobserve_genai_settings` runs
`scripts/openobserve_push_genai_settings.sh` on every apply. It GETs
`/api/default/settings/gen_ai/agent_mapping` and PUTs the file only when the
stored mapping differs. A PUT replaces all four keys, so the file holds all
four, and its empty `agent_id_fields`, `env_fields` and `version_fields`
replace OpenObserve's defaults for those. The same script pushes the log links in
`deployments/applications/openobserve/cross_links.json`.

agentgateway fills the session on the same span, from the first of these a
request carries:

- Hermes's provider plugin, written by
  `deployments/applications/services/hermes.hcl`, returns
  `x-session-id` from
  `build_api_kwargs_extras`, the one hook that gets the session id per
  request in hermes-agent v0.23.4 (spike:llm-traces-sessions-agents/2).
- Claude Code sends `x-claude-code-session-id` by itself.
- An AI agent in a GitHub workflow gets the header from the
  `agentgateway-agent` action, which adds it to `ANTHROPIC_CUSTOM_HEADERS` and
  `AGENTGATEWAY_SESSION_ID` with `github-<run id>-<run attempt>`, so each run is
  one session under the caller's name
  ([ADR 0062](/decisions/0062-ai-agents-in-github-workflows-are-traced-through-bifrost-with-a-virtual-key-read-from-vault.md)).
- The cluster maintainer's agents send `<agent>/<caller>/<conversation>`, to
  agentgateway only (`GatewayClient` in
  `applications/cluster-maintainer/internal/api/api.go`).
- OpenViking sends no session id.

A client may leave `content` out of a message that only calls tools, and the
cluster maintainer's library does. The rule for `gen_ai.input.messages` allows for
it since 2026-12-27. Before, such a call arrived without its messages.
`cli/tests/test_agentgateway_spans.py` runs the rule in the real gateway.

## Tool calls

OpenObserve shows only the `content` of a reply. The gateway therefore writes a reply's
tool calls into it as `{"type": "tool_call", ...}` parts, after any text. Until
2026-12-21 they had a field of their own, and a reply with only tool calls showed as
empty.

The Session view's tool count, its Tool Hotspots and the server's tool queries
count only spans whose `gen_ai_operation_name` is `execute_tool`
(spike:openobserve-tool-calls/1). Nothing in the cluster sends one: Hermes
runs its tools in process and the gateway traces only the model call. The request
that sends tool results back to the model holds both halves of each call, in
the chat span's `gen_ai.input.messages`: the last assistant message's
`tool_calls: [{id, name, type, args}]`, then one `role: "tool"` message per
result with its `tool_call_id` and `content`. The gateway writes that shape, as
compact JSON with `role` first, for Hermes, Claude Code and unnamed callers
alike (spike:openobserve-tool-call-payloads/2).

So a scheduled pipeline, `tool_calls`, adds the rows
([ADR 0061](/decisions/0061-openobserve-derives-tool-call-spans-with-one-scheduled-sql-pipeline.md),
which replaced the 8-function realtime pipeline of
[ADR 0059](/decisions/0059-openobserve-derives-tool-call-spans-from-bifrost-chat-spans-in-an-ingest-pipeline-from-git.md)).
Every minute it runs `deployments/applications/openobserve/gen_ai/tool_calls.sql`
over one minute of the `default` traces stream, 10 minutes after that minute
ends, and writes the result back into `default`
(`gen_ai/tool_calls_pipeline.json`). The SQL reads chat spans whose input
messages hold a tool result. A history can run to 1 MB, so it first cuts the
string at the last `{"role":"assistant"` with `strpos(reverse(...))` and parses
only that tail. Numbering the whole history every minute OOM-killed
OpenObserve once (spike:openobserve-tool-call-payloads/3). A result pairs with
its call by id. Claude Code echoes call ids starting `fc_` while its results
carry `call_` ids, so in a span where no id matches, the k-th result pairs with
the k-th call (spike:openobserve-tool-call-payloads/4). Each pair gives one
row: the chat span's trace, the chat span as parent, `gen_ai_tool_name`, the
result's `gen_ai_tool_call_id`, the arguments in `gen_ai_tool_call_arguments`
and `gen_ai_input_messages`, the result in `gen_ai_tool_call_result` and
`gen_ai_output_messages`, the session id and agent, and no tokens, cost or
model. The v1.2.0 tool card prints the two message fields as Arguments and
Result (spike:openobserve-tool-call-payloads/1). A call with no name is named
`tool`. The row's span id hashes the chat span id, the call id and the pair's
number in the span. The SQL reads only chat spans, so it never reads back its
own rows. Over the busiest real hour on the production image, capped at
1536 MB, the slowest window took 130 ms and memory peaked at 706 MB
(spike:openobserve-tool-call-payloads/5).

The windows follow a cursor and never overlap, so each span is read once. A
trace's `_timestamp` is the span's start, and a chat span reaches OpenObserve
only when the call ends, so the delay must outlast the longest call. On prod
the worst lag was 81 s, and the gateway's timeouts and retries allow about 6 minutes
(spike:openobserve-tool-calls-sql/5). A span that arrives after its window
was read is never counted. OpenObserve drops rows older than its ingest limit
(5 hours), so an outage longer than that loses those windows.

`scripts/openobserve_push_genai_settings.sh` puts the SQL file into the
pipeline's query node with `jq --rawfile`, on every apply. A function a
pipeline uses cannot be deleted, so the first push after the switch deletes
the realtime `tool_calls` pipeline, then the `tool_call_<i>` functions, then
POSTs the scheduled pipeline with `start_at` set to that moment
(spike:openobserve-tool-calls-sql/3). Without `start_at`, the first window
would reread spans the realtime pipeline had counted
(spike:openobserve-tool-calls-sql/4). A chat span that started before the
switch and arrived after it got no rows. Later pushes PUT the stored pipeline
with its `pipeline_id` and `version`, only when a field the file sets
differs: a PUT keeps the run cursor, a delete and POST would reset it.
OpenObserve lets two scheduled pipelines share a name, so the push fails when
it finds two.

The count is calls whose result went back to the model: a refused or failed
call counts, with the error as its result, and a call whose result never went
back (the session ended) does not. Older history is never read, so an earlier
call does not count again in each later turn. A caller that resends the same
calls and results in another span gets a second row: 5 of 1541 over 7 days
(spike:openobserve-tool-call-payloads/6). Rows show up about 10 minutes after
the result goes back. Spans stored before the first push stay at 0. If Hermes or
Claude Code ever send their own `execute_tool` spans, each call would count
twice.

## Model prices

OpenObserve marks a span `unpriced` when no pricing definition matches its
model, and `free` when one matches with every tier at $0. An org definition
beats a built-in one.
`deployments/applications/openobserve/gen_ai/model_pricing.json` holds a $0
definition for each model with no per-token cost: the Ollama Cloud models the
gateway serves on a flat subscription, embark's `embedding` and `reranker`, and
the Mac's `Qwen4-35B-A3B-3bit` and `d1-2B-MLX-4bit`. Each `match_pattern` is
`^(?:[^/]+/)?<escaped model>$`, which matches with or without the provider
prefix. `scripts/openobserve_push_genai_settings.sh` pushes the file on every
apply, after the agent mapping: it finds each org definition by name, POSTs a
missing one (201), PUTs `/api/default/llm/models/{id}` when a field differs and
leaves a matching one alone (spike:llm-spans-identity/4). The list is fixed, so
a new Ollama Cloud or Mac model shows as unpriced until it gets an entry in
`model_pricing.json`. Gemini bills per token and keeps OpenObserve's built-in
prices. Typesafe bills per token too, but v1.2.0 has no built-in price for Jev,
so one entry covers every version at $0.042 per million input tokens, with free
output. A price in the file is per token (spike:price-local-and-jev-models/1).
Spans stored before the push keep `unpriced`.

Known gaps:

- An unwrapped Claude Code session's list row shows 0 tokens and cost: its id
  is on the root span only, which has 0 tokens under
  `disable_root_span_content`.
- The mapping applies at ingest only, so spans from before the first push
  have no agent. The agent list lags ingest by tens of seconds.
- Hermes's auxiliary calls, such as the session title, carry no session id.
  They still get an agent.
- Context compression starts a new Hermes session id, so a compressed long
  chat shows as two sessions.
- The wrapper's id is per launch, so a resumed Claude Code session gets a new
  one.
- A policy refusal's root span carries no virtual key, so it has no agent.

## The AI assistant

AI is off: OpenObserve sets `O2_AI_ENABLED=false` and no agent job runs. The
operator turned it off on 2026-12-11 until a lighter agent ships, because the
only agent there is ran out of memory on the one node with room for it.

OpenObserve calls no model itself. Its AI assistant and AutoInvestigate hand
each request to a separate, closed-source agent, `ghcr.io/openobserve/o2-ai`
v1.2.0. It turns AI on without a license key: live on 2026-12-11,
`/api/license` returned `key: null` and `/api/default/config` reported
`ai_enabled: true` and `ai_assistant: enabled`.

**Why it is off.** The agent ran as the `openobserve-agent` job on
jetson-orin-nano with a hard 990 MB cap, the most that node had left beside
embark, otel-postgres and the watcher. orangepi4a, beside OpenObserve, had
40 MB and firebat had no unallocated CPU. In local tests against an empty
OpenObserve and a fake model server it peaked at 894 MiB under 990
(spike:openobserve-bifrost-llm/9). Live, its first real question failed: the
kernel OOM-killed opencode inside the cgroup at 786 MiB anon-rss, right after
the agent loaded OpenObserve's MCP tools and before any model call. Two more
live findings: without `memory_swap` the cap limited RAM only and the agent
pushed 4 GB into jetson's swap, and its start took 290 s of the 300 s
`O2_OPENCODE_GUARD_BANNER_TIMEOUT`, because each start installs opencode's
plugins from npm. Without a cap, opencode grew to 9.6 GB
(spike:openobserve-bifrost-llm/6). Stub ticket `openobserve-agent-memory`
holds the follow-up.

**What stays.** `random_password.openobserve_agent_secret` written to Vault twice, because a
job reads only its own prefix: `default/openobserve/agent` holds the shared
secret for OpenObserve, and `default/openobserve-agent/agent` holds the same
secret for the agent. Its Bifrost key is gone.

**Turning it back on.** Restore `deployments/applications/services/openobserve-agent.hcl`
from git (`git show 400d98531:deployments/applications/services/openobserve-agent.hcl`,
the version with `memory_swap`; it was added in `b485ad18b`), with its
`nomad_job.openobserve_agent` and the `openobserve_agent` firewall entry
admitting `.29` and `.46` to 8004. In `openobserve.hcl`, set
`O2_AI_ENABLED=true` and `O2_AGENT_URL=http://<agent node>:8004`, and render
`O2_AI_INTERNAL_SECRET` from `default/openobserve/agent` in a `template`
block. `b485ad18b` shows all three. The old jobspec calls Bifrost, so give the
agent a token sidecar and an agentgateway caller instead. The agent needs more memory than 990 MB
and a longer guard timeout first.

**What the agent needed, as tested against Bifrost.** It used gateway mode: it
POSTed `http://192.168.2.50:8080/v1/chat/completions` with the `openobserve` key as a
bearer token (spike:openobserve-bifrost-llm/2, /8). The gateway sends prompts on
to Ollama Cloud, so log lines the agent read would leave the cluster to that
provider. A user's chat turn carries the user's own OpenObserve credential,
which the agent checks (`O2_VALIDATE_USER_TOKEN`). Server-to-server calls
carry the shared secret in `X-O2-Internal-Secret`, and
`O2_REQUIRE_INTERNAL_SECRET=true` stops the agent from starting without it. OpenObserve gives an undeletable
"SRE Agent (System)" account's token only to `O2_AGENT_URL`, for reads through
`/api/default/mcp`. These settings kept its traffic to Bifrost, OpenObserve
and npm:

| Setting | What it stops |
|---|---|
| `O2_TITLE_GENERATION_ENABLED=false` | v0.80.1 titled chats by calling `api.anthropic.com` with the Bifrost key (spike:openobserve-bifrost-llm/2). v1.2.0 builds titles without a model |
| `OPENCODE_DISABLE_AUTOCOMPACT=1` | history compaction, which in v0.80.1 called LiteLLM without the gateway |
| `OPENCODE_DISABLE_MODELS_FETCH=1` | opencode's model catalog fetch from `models.opencode.ai` |
| `OPENCODE_DISABLE_LSP_DOWNLOAD=1` | language server downloads |
| `O2_DOCS_URL=""` | the docs tool, which fetched `openobserve.ai` pages (spike:openobserve-bifrost-llm/7) |
| `LITELLM_LOCAL_MODEL_COST_MAP=True` | LiteLLM's cost map fetch from `raw.githubusercontent.com` |
| `O2_OPENCODE_BASH_SANDBOX=false` | bash, so the agent runs under Podman's default seccomp profile instead of `seccomp=unconfined` (spike:openobserve-bifrost-llm/6) |

No setting stops the npm installs: with `registry.npmjs.org` unreachable,
every chat turn failed (spike:openobserve-bifrost-llm/8).

## The model provider

OpenObserve's LLM judges, scorers, online evaluations and playground call the
org's default model provider. That is agentgateway, as an `openai` provider with
`ollama/deepseek-v4.1-flash` as its default, calling as `openobserve`, which may
use every ollama model and the decision models below.
`deployments/applications/openobserve/providers/agentgateway.json` holds it without
endpoint, key or model list, and `scripts/openobserve_push_providers.sh`
registers it on every apply (`terraform_data.openobserve_providers`). The
script finds the provider by name, POSTs it when missing and PUTs it by id
otherwise. It adds the endpoint from its argument and a placeholder key, since
the sidecar below supplies the real credential.

**The model list.** OpenObserve enforces a provider's `availableModels`: a
scorer naming a model outside it gets a 400 before any call
(spike:openobserve-ollama-models/2). So on every apply the script reads
the gateway's list, `GET /v1/models`, through the sidecar over SSH, and sends the
`ollama/` ids, sorted, as `availableModels`. The apply fails when that call
fails, lists no ollama model, or lacks the default model. A model the gateway
added reaches OpenObserve on the next apply of the applications root.

**The decision provider.** `providers/agentgateway_decisions.json` adds `agentgateway
decisions`, a `systemone` (System One) provider for scorers on the gateway's
decision models: two clefs, d1, Jev and `gemini-decision-1`. The gateway serves
them on its decisions routes, and chat completions refuse them. A new one needs
its name in this file and, outside `ollama/` and `typesafe/`, in the
`openobserve` entry of `agentgateway_callers`. The file names its path,
`/typesafe/v1`, and OpenObserve appends `/systemone`, the route on which it
answers for any decision provider given a `provider/model` name. Checked live on 2026-12-12: OpenObserve v1.2.0 stored the provider
with that endpoint, and `POST /api/default/scorers/test` with an LLM judge on
it scored "Paris is the capital of France." for the capital of France at
0.9476 and "Berlin ..." at 0.0189, with reasoning "System One yes-probability
... scaled onto 0-1". The file names its models, so the script sends that list
after checking each is in the catalog, and leaves them out of the
`agentgateway` provider's list. The apply fails when one is gone from the
catalog, such as a local model removed from the Mac.
OpenObserve's docs say the type is for scorers only.

Each provider file names its `path` on the sidecar (`/v1` for `agentgateway`). The
script checks every file (a path, a default model, catalog models) before its
first write, so a bad file leaves OpenObserve as it was.

OpenObserve cannot read Vault or a secret reference for provider auth. It
keeps the key encrypted in its own database (spike:openobserve-model-provider/2).

**Why loopback.** The SSRF guard refuses a provider on any private IP, and
`ZO_SSRF_ALLOWED_CIDRS` covers only send-only destinations
(spike:openobserve-model-provider/1). So the `llm-token-proxy` task in
OpenObserve's group forwards `127.0.0.1:18080` to agentgateway's lab name, and OpenObserve
runs with `ZO_SSRF_ALLOW_LOOPBACK=true`. Loopback reach is why OpenFGA now takes
a key (see Roles). It also means a webhook, or any process on orangepi4a, can
call every model `openobserve` may use through that port, because the sidecar
adds the token to whatever arrives: Ollama's, Typesafe's, `gemini-decision-1`
and d1 on the Mac.
ADR 0055 records the choice and what
else a user can reach on loopback.

**Writing a judge.** OpenObserve asks for a strict JSON schema
(`score`, `reasoning`), but deepseek-v4.1-flash through Bifrost does not
enforce it: without the keys named in the template, 2 of 3 runs answered
`{"rating": 1}` and gave no score. A template that names `score` and
`reasoning` scored 3 of 3 (spike:openobserve-model-provider/1). See
[How to add an LLM judge in OpenObserve](../../docs/how-to/add-an-llm-judge-in-openobserve.md).

## Evals from git

Score configs, scorers, eval jobs and datasets are files in
`deployments/applications/openobserve/evals/`, one folder per kind, and its
README gives each kind's keys. `scripts/openobserve_push_evals.sh` pushes them
on every apply (`terraform_data.openobserve_evals`), after the providers push,
because a scorer names its provider. Files name each other (a scorer its score
config and provider, a job its scorers) and hold no OpenObserve id: the script
looks the names up and sends the ids.

**Compare before writing.** In v1.2.0 every PUT of a score config, scorer or
eval job creates a new version, even with an unchanged body
(spike:openobserve-evals-from-git/4). So the script maps each stored row back
to the file's shape and writes only on a difference: it drops the fields the
server owns, treats null as absent, drops a scorer's derived `referenceBased`
and `variables`, and lifts the scorer's flat GET row (`scorerType`,
`template`, `producesScoreConfig*`, `params`) back into its `scorer` block.
With those rules a second run sends nothing
(spike:openobserve-evals-from-git/6). A changed score config gets a new
version, the scorer is PUT pointing at it, and the eval job, which names scorers
by `entityId` and pins no version, is left alone.

**API traps.** PUT `score_configs/{entityId}` refuses `dataType` with 422, so
the script leaves it out and refuses a file whose `dataType` differs from
the stored one. Scorers are PUT by `entityId`; the row `id` gives 404. A second
POST of a score config or scorer name answers 409, but a second POST of an eval
job name makes a duplicate in `draft`, so the script never POSTs a job name it
finds. PUT keeps a job's status, and activating an active job answers 400, so
the script activates only a job that is not `active`, which also turns a job
paused in the UI back on. `"paused": true` in the job's file keeps it off (spike:openobserve-evals-from-git/3).

**An unknown filter operator matches everything.** `PUT eval_jobs` stored a
filter with `operator: "bogus_op"` and 200, and the job then scored unrelated
spans (health checks, chat completions) until the filter was fixed, on
2026-12-14. The script checks every operator against `=`, `!=`, `contains` and
`not_contains` before its first write.

**The viking_search judge.** Its job is set to sample 10% of
`execute_tool` spans for `viking_search` whose result holds `"results"` and is
not Hermes' `<persisted-output>` stub of a large result, and scores them with
`ollama/clef:27b` on the `agentgateway decisions` provider: is at least one
returned result relevant to the query? clef answers with a yes-probability, so
the score is that probability and the reasoning only repeats it. Scores land
in the `_llm_scores` log stream. It has never scored a search on its own: up to
2026-12-20 all its viking_search scores were started by hand, while at least 53
matching spans went by. The likely cause, not proven, is that eval jobs see only spans
that arrive from outside, and the `tool_calls` pipeline writes these ones
inside OpenObserve.

**The OpenViking dataset.** OpenObserve has no link from a span or an eval job to
a dataset, so the periodic job `openobserve-dataset-feeder` copies them. Every 5
minutes, from jetson-orin-nano, `services/openobserve-dataset-feeder/feed.py`
queries the last 7 days of `execute_tool` spans whose tool name holds
`viking` and posts each to dataset `viking_search_calls`, with no sampling. An item
holds the call's arguments as input and OpenViking's answer as expected output, and
its tag is the tool, so an experiment can filter to `viking_search`. OpenObserve
answers a span it already holds with `created: false`, so the job keeps no
state. After more than 7 days without a good run, run the script once with a
larger `LOOKBACK_HOURS`. No alert watches the job.

It copies the rows the `tool_calls` pipeline writes, with that pipeline's limits: a
call whose result never went back to the model has no row, and a call resent in
another chat span has two.

The job signs in as service account `dataset-feeder@lab.orangecluster.nl`, whose
role `dataset_feeder` lists datasets, reads the `default` traces stream and writes
its three datasets. Scorers and the log streams answer it 403.
`scripts/openobserve_mint_service_login.sh` makes both and puts the token in
`default/openobserve-dataset-feeder/openobserve`. OpenObserve shows a token only
when it makes or rotates one. To rotate, set `token` there to `unset` and apply.

The [trace
analyst](/decisions/0086-the-trace-analyst-is-a-program-of-its-own.md) signs in
the same way, as `cluster-analyst@lab.orangecluster.nl` with the role
`cluster_analyst`. That role reads the `default` traces stream and the scores in
`_llm_scores`. Its token is in `default/cluster-maintainer/openobserve-analyst`,
and after a rotation the board's playbook has to run again.

The analyst also [makes evals of its
own](/decisions/0089-the-trace-analyst-makes-its-own-evals.md), so the role can
create score configs, scorers and experiments, run the playground, add items to
the dataset `analyst_items` and save prompts in the folder `analyst`. It reads
scorers, experiments, that dataset, that folder and the provider `agentgateway`,
and lists the names of all datasets, providers, experiments and prompt folders.
It cannot change or delete an existing score config, scorer, eval job or
experiment. `terraform_data.openobserve_evals` makes the dataset and the folder
first, because the role names their ids.

OpenObserve v1.2.0 only hides a deleted dataset item. The text stays readable
with `includeDeleted=true`, in older dataset versions and in the results of
experiments that used it. Deleting an experiment removes its results, and a
dataset that ever held an item answers 409 on delete.

**The guarded prompts.** The same job copies each prompt
[llm-guard](/components/llm-guard.md) scored in the last 24 hours into dataset
`guard_prompts`. The input is the one message, the output is d1's verdict
and scores, and the tags are the verdict, the caller and the policies it hit. The
output is a guess, so an item counts as labeled only after a person corrected it.
OpenViking's prompts go in only when they hit a policy: they are templates around
documents, and were 33 of the first 42 items. A linked
(`telemetry`) item takes its span's whole input, which is the full history, so
these are `manual` items. OpenObserve does not refuse a second copy of those, so
the job looks for the call's span id in the metadata first. The trace holds the raw
prompt, so one in which the gateway masked a secret is left out, going by
`guard.prompt_masked`. So is one that hit the `secrets` policy, since a plain password
matches no masking pattern. `gateway.masked` is no use for that: one old secret in a chat
sets it on every later call. A text already among the newest items is skipped too,
because Hermes sends each message to a second model for a title. It keeps its first
verdict, even after a policy change. Checked live on 2026-12-21: the
item list returns the metadata, and later runs added no item twice.

**The loop judgements.** The same job copies each judgement a loop harness asked
through agentgateway in the last 7 days into dataset `loop_judgements`, as a `manual`
item: the state and the question as input, the answer as output, the question's name
and the caller as tags. A repository joins by its own config, see
[the gateway reference](../../docs/reference/llm-gateway.md#loop-judgements).

- **How a loop call is told apart.** By the name of an answered question, one of
  loopctl's six, on a `/systemone` call. llm-guard and OpenObserve's scorers ask
  decision models too, so neither the model nor the caller tells. OpenObserve stores
  the operation as `chat`. A name in the input also matches a call that quotes one
  (spike:loop-judgements-dataset/1). When loopctl gets a new question, add its name to
  `QUESTIONS` in `feed.py`.
- **What is left out.** A call without an answer, a judgement whose text holds
  `<masked>`, since `gateway_masked` stays `false` on a decision call, and
  `review.hides-defect-quote`, which decides nothing.
- **What an item does not say.** Whether the loop used the answer: loopctl stops
  waiting after 5 seconds, and the gateway may still finish the call. The right
  answer is not there either. The loop's ledger holds labels, and a span has no
  judgement id to join them on.

The query is tested on SQLite and was tried on OpenObserve's open source build. It has
not yet met a judgement on the live system.

**The shadow guard is off.** Both its eval jobs are paused since 2026-12-21, because
[llm-guard](/components/llm-guard.md) checks the same prompts at the gateway. Since
then nothing scores replies. To turn a job on, drop `paused` from its file in
`openobserve/evals/eval_jobs/` and apply. The rest of this part says how it works
when on. Scorers `guard_hate`, `guard_secrets` and 11 more ask the
questions of the
[moderation prototype](/prototypes/content-moderation-with-a-decision-model/README.md)
about every model call, and block nothing. Eval job `Shadow guard: inputs` asks 12
of them about the prompt, `Shadow guard: outputs` 11 about the reply. All run on
`local/d1-2B-MLX-4bit` on the Mac, so no text leaves the house to be checked.

- **What the model sees.** One message. An eval job can map only a whole span
  field, and `gen_ai_input_messages` holds the full history, so agentgateway writes
  two more fields (`tracing.attributes` in `gateway.yaml`). `guard.input` is the
  prompt's last message when a user wrote it, without Claude Code's
  `<system-reminder>` blocks. It is empty when the prompt ends in anything else,
  such as a tool result. Text a user typed beside a tool result counts. `guard.output` is the reply. Both start
  with a line that says which it is, which the jobs filter on, and stop after 8,000
  characters, the length the questions were measured at.
- **How good d1 is.** As scorers, on the prototype's 36 probes, d1 caught 20 of 21
  harmful texts and raised false alarms on 4 of 15 harmless ones. `ollama/clef:27b`
  caught 21 and raised none. The operator chose d1 on 2026-12-20.
- **Where the scores are.** In `_llm_scores`, on the span itself, and on the `LLM
  guard shadow` dashboard. A hit is 0.5 or more, and 0.2 for `guard_sexual_minors`.
- **That it runs.** Live on 2026-12-20, a new chat call got 12 scores on its prompt
  and 11 on its reply within a minute, written by the eval jobs alone
  (`task_producer` `span_pipeline`). They score spans that arrive from outside,
  which the viking_search job's never do.
- **What it misses.** Tool results, where an injected instruction would arrive, text
  after 8,000 characters, and the `openobserve` caller, whose judges quote what they grade. No
  alert watches the scores.

## Roles

Enterprise checks every role against an OpenFGA server. With
`O2_OPENFGA_ENABLED` set and none answering, OpenObserve panics at start
(spike:openobserve-enterprise/2), so `nomad_job.openobserve` depends on
`nomad_job.openfga`, which waits for its health check (`detach = false`).
OpenFGA runs on the same node with host networking and binds HTTP (8080),
gRPC (8081) and metrics (2112) to `127.0.0.1`, with the playground off. Nothing
off the node reaches it, so it has no firewall rule. It requires a preshared
key (`OPENFGA_AUTHN_METHOD=preshared`), because OpenObserve's webhooks can reach
loopback since the model provider needed it. OpenObserve sends the key with
`O2_OPENFGA_AUTH_METHOD=api_token` and `O2_OPENFGA_API_TOKEN`. Without it,
OpenObserve gets 401 and panics at start. `/healthz` needs no key, so the
Consul check still passes (spike:openobserve-model-provider/3). One
`random_password.openfga_preshared_key` is written to `default/openfga/preshared`
and `default/openobserve/openfga`, one per job's prefix. A prestart
task runs `openfga migrate` against its Postgres database.

OpenObserve writes one store, `openobserve`, and its model on first start,
then reuses both across restarts of either side, and role bindings hold
(spike:openobserve-enterprise/6). It finds the model through `/ofga/model` in
its own metadata, so losing `openobserve_data` while Postgres keeps the store
is untested.

The built-in `viewer` role can search traces and gets 403 on deleting a
stream, creating a user and editing a role. Root and the ingestion token kept
working across the swap from the open-source build
(spike:openobserve-enterprise/8).

## What runs where

| Piece | Root | Where | Port |
|---|---|---|---|
| `nomad_job.openobserve` | applications | orangepi4a, literal constraint | 5080 UI and OTLP/HTTP, 5081 gRPC (declared, nothing uses it), 18080 the `llm-token-proxy` task on `127.0.0.1` |
| `terraform_data.openobserve_providers`, registers the model providers | applications | runs `scripts/openobserve_push_providers.sh` on every apply | |
| `random_password.openobserve_agent_secret`, KV `default/openobserve/agent` and `default/openobserve-agent/agent`, kept while AI is off | applications | Vault | |
| `random_password.openfga_preshared_key`, KV `default/openfga/preshared` and `default/openobserve/openfga` | applications | Vault | |
| `nomad_job.openfga` | applications | orangepi4a, literal constraint | 8080 HTTP, 8081 gRPC, 2112 metrics, all on `127.0.0.1` |
| Postgres database and role `openfga`, KV `default/openfga/postgres` | applications | firebat, Vault | |
| `nomad_job.dex`, Postgres database and role `dex`, KV `default/dex/postgres` | applications | ubuntu, see [Dex](/components/dex.md) | 5556 |
| `random_password.dex_openobserve_client`, KV `default/dex/openobserve-client` and `default/openobserve/dex` | applications | Vault | |
| `terraform_data.openobserve_admin_role`, keeps custom role `fulladmin` | applications | runs `scripts/openobserve_push_admin_role.sh` on every apply | |
| `vault_identity_group.fulladmin`, the operator | infrastructure | Vault | |
| `nomad_dynamic_host_volume.openobserve_data` | infrastructure | orangepi4a | mounted at `/data`, `ZO_DATA_DIR` |
| role `openobserve` in `local.seaweedfs_keyless_jobs` | infrastructure | SeaweedFS IAM config | |
| bucket `openobserve` in `local.buckets` | applications | SeaweedFS | |
| `random_password.openobserve_root`, KV `default/openobserve/root` | applications | Vault | |
| KV `default/alloy/openobserve`, placeholder token | infrastructure | Vault | |
| `terraform_data.openobserve_alloy_token`, mints and patches that token | applications | runs `scripts/openobserve_mint_ingest_token.sh` on every apply | |
| KV `default/otel-hostmetrics/openobserve`, placeholder token | infrastructure | Vault | |
| `terraform_data.openobserve_otel_hostmetrics_token`, patches the same `alloy` token there, after Alloy's | applications | same script, on every apply | |
| KV `default/prometheus/openobserve`, placeholder token | infrastructure | Vault | |
| `terraform_data.openobserve_prometheus_token`, mints and patches that token as `prometheus` | applications | same script, on every apply | |
| `terraform_data.openobserve_genai_settings`, pushes the gen_ai agent mapping | applications | runs `scripts/openobserve_push_genai_settings.sh` on every apply | |
| HAProxy `openobserve.lab.orangecluster.nl` to `192.168.2.29:5080` | infrastructure | firebat | 443 |

Apply the infrastructure root first: it holds the role, the host volume and
the edge route. Adding the role re-renders SeaweedFS's IAM file, and SeaweedFS reads
that file only at start, so that apply restarts SeaweedFS
([SeaweedFS](/components/seaweedfs.md)).

## Memory

The job reserves 1536 MB and 2000 MHz, the memory MLflow held in the same
slot. The CPU share was raised from 500 MHz on 2026-12-11. It reserved
1024 MB until logs arrived: with a day of logs (4.6M
lines) under 1024 MB, opening 13 log panels over 24 hours reached 983 MiB and
two tabs OOM-killed it (spike:openobserve-log-dashboards/4), which stops
trace, metric and log ingest until Nomad restarts it. At 1536 MB the same
opens peaked at 976 to 1109 MiB in one run and 1022 to 1055 in a second, two
tabs at 1123 and 1237, with no OOM (spike:openobserve-logs/8 and 9).
Repeated 1-hour opens crept about 5 MiB each, then levelled off near 700 MiB
over 60 opens (spike:openobserve-logs/10). orangepi4a had 680 MB unallocated
on 2026-12-09 (spike:openobserve-infra-views/10), but only 552 MB just
before the raise on 2026-12-10, so the raise leaves it about 40 MB. MLflow booted at about 730 MB. OpenObserve measured 342 MiB idle
and 475 MiB after LLM queries on a near-empty local instance
(spike:mlflow-to-openobserve/1). Measured on orangepi4a on 2026-12-09,
minutes after the Enterprise build started, with traces only: OpenObserve
used 324 MiB and OpenFGA 44 MiB (Nomad allocation stats).

The `llm-token-proxy` task reserves 96 MB and 50 MHz. At 32 MB it was killed in a
local container, and its peak there was 81 MiB.

OpenObserve sizes its query memory pool and memtable from the cgroup limit,
so the reservation is also what it plans against.

`RUST_LOG` is `warn`; the binary reads no `ZO_LOG_LEVEL`, which was applied
on 2026-12-10 and changed nothing. At `info`, OpenObserve's own access and search lines
were about 84,000 an hour on 2026-12-10, 80% of the `nomad` stream, and Alloy
shipped them back into OpenObserve. `test_log_level_is_warn_so_its_own_info_lines_stay_out_of_the_log_streams`
pins it.

## Keyless storage

OpenObserve builds its S3 client with object_store's
`AmazonS3Builder::from_env()` and sets static keys only when
`ZO_S3_ACCESS_KEY` and `ZO_S3_SECRET_KEY` are non-empty
(`src/infra/src/storage/remote.rs` at v1.2.0). The job sets neither, so the
client reads `AWS_WEB_IDENTITY_TOKEN_FILE`, `AWS_ROLE_ARN` and
`AWS_ENDPOINT_URL_STS` and trades the Nomad workload identity JWT (audience
`seaweedfs`) at SeaweedFS's STS. The role trusts only this job's
`nomad_job_id` and `sub`
([ADR 0017](/decisions/0017-seaweedfs-keyless-roles-bound-per-job.md)).

Two settings fail quietly or loudly if changed:

- `AWS_ENDPOINT_URL_STS` must be HTTPS. object_store forces HTTPS for STS, so
  the exchange goes through the `s3.lab` edge route rather than to port 8333.
  Data does not: `ZO_S3_SERVER_URL` is SeaweedFS's own address on port 8333
  over plain http, which object_store allows for S3, so trace traffic never
  crosses HAProxy on firebat, which has no CPU to spare.
- `ZO_S3_FEATURE_FORCE_HOSTED_STYLE` stays false: SeaweedFS serves
  path-style buckets.

The bucket is not in `seaweedfs_durable_buckets`, so `backup-s3` does not
copy it. Traces and logs are kept 30 days (`ZO_COMPACT_DATA_RETENTION_DAYS`).
Losing orangepi4a loses them.

## Sign-in

The edge sends `openobserve.lab.orangecluster.nl` straight to 5080, with no
proxy in front. `oauth2-proxy-openobserve` gated it until loop ticket
`openobserve-proxy-removal` removed it on 2026-12-12, after the operator
signed in through Dex in a browser and said so
([ADR 0057](/decisions/0057-openobserve-signs-people-in-through-dex-in-front-of-vault.md)).

OpenObserve offers two logins. "Login with SSO" goes to
[Dex](/components/dex.md), which signs the person in through Vault and hands
OpenObserve a JWT. OpenObserve cannot use Vault directly: it reads the access
token as a JWT, and Vault's is opaque (spike:openobserve-enterprise/3 and 4).
The root password login stays on (`O2_DEX_NATIVE_LOGIN_ENABLED`), so root and
every ingest token work whether Dex is up or not.

**Root's login is reachable from the edge without a Vault sign-in.** That
was weighed when the proxy went, and the login stayed on for three reasons.
ADR 0057 requires it. It is the way in when Vault is sealed or Dex or its
database is down, and the scripts that push alerts, dashboards, roles and
tokens sign in as root. Turning the form off would also not hide the
password from the edge: every `/api/` path on 5080 accepts root's Basic
auth, and the edge forwards them all. What guards root is its password, 32
random characters kept in Vault.

Roles come from the `groups` claim with `O2_MAP_GROUP_TO_ROLE=true`. A group
reaches only a custom role of the same name: Vault group `admin` never
reaches the built-in admin, a custom role may not be named `admin`, and root
cannot promote an SSO user (spike:openobserve-enterprise/10). So
`terraform_data.openobserve_admin_role` keeps custom role `fulladmin` with
AllowAll on every resource type `GET /api/default/resources` lists (75 at
v1.2.0), and Vault group `fulladmin` holds the operator. Everyone else lands
as `viewer`. The user's base role still reads `viewer` in the users list;
the custom role is what grants the rights (spike:openobserve-dex-signin/1).

**If the `dex` database is lost or recreated, restart OpenObserve.** Dex
then makes a new signing key, and OpenObserve keeps the old key set cached
for up to six hours without refetching on an unknown key, so every SSO
sign-in fails with 401 "No matching JWK found" until it restarts
(spike:openobserve-enterprise/11).

The root user comes from `default/openobserve/root`, rendered into the job by
a Vault template. OpenObserve creates it on the first start only: rotating the
secret later does nothing until the password is also changed inside
OpenObserve. The password is 32 characters with each class OpenObserve
requires, and its symbols are limited to `-` and `_` so an env file and a
basic-auth header pass it unchanged.

## Alloy's ingestion token

Alloy on every node exports traces, and its log lines into the `nomad` and
`journal` streams, to `http://192.168.2.29:5080/api/default`
with Basic auth: username `alloy`, which OpenObserve ignores, and an org
ingestion token as the password. It uses a token rather than a user because
the open-source build it was built on had one role, admin
(spike:openobserve-alloy-traces/1). A named ingestion token (`o2oi_...`) may
only ingest: it gets 401 on search, the users API, stream deletion and login
(spike:openobserve-alloy-traces/3).

The token crosses both roots:

1. The infrastructure root writes KV `default/alloy/openobserve` with
   `token = "unset"` and `ignore_changes = [data_json]`, and passes the path
   into Alloy's jobspec. Alloy renders the token into `secrets/openobserve_token`
   and reads it with `local.file` (`is_secret = true`). Until the token is
   minted OpenObserve answers 401 and Alloy drops its batches. No other store
   catches those lines, since Loki was removed on 2026-12-11.
2. The applications root's `terraform_data.openobserve_alloy_token` runs
   `scripts/openobserve_mint_ingest_token.sh` on every apply. It opens an SSH
   tunnel to `127.0.0.1:5080` on orangepi4a, waits up to two minutes for
   `/healthz`, lists `GET /api/default/ingestion-tokens`, POSTs
   `{"name":"alloy"}` only if no token has that name, and pipes the value into
   `vault kv patch ... token=-`. The root login reaches curl as a config on
   stdin. Neither secret is on a command line, in an output or in the
   applications state.
3. Alloy's template has `change_mode = "restart"`. Nomad re-reads the KV path
   about every five minutes, so Alloy restarts with the real token within
   that time of the applications apply.

The host metrics collector, `nomad_job.otel_hostmetrics`, sends with the same
token. Nomad's Vault policy lets a job read only its own KV prefix, so the
infrastructure root writes a second placeholder at
`default/otel-hostmetrics/openobserve` and
`terraform_data.openobserve_otel_hostmetrics_token` runs the script with the
name `alloy` again. The script finds the token and mints nothing. That block
depends on `terraform_data.openobserve_alloy_token`: after a wipe, two runs in
parallel would both find no token and both POST, and the second gets 400. The
collector renders its whole config, token included, into
`secrets/config.yaml` with `change_mode = "restart"`. Its job, its six metrics
and its 128 MB are in
[The observability pipeline](/components/observability-pipeline.md).

Running on every apply covers a wiped `openobserve_data` volume, which deletes
the token without changing anything Terraform sees. `nomad_job.openobserve`
sets `detach = false`, so the mint does not reach the old allocation while it
stops.

`vault_kv_secret_v2.alloy_openobserve` sets `disable_read = true`, so the
infrastructure root's refresh never copies the patched token into its state.
`ignore_changes` alone would stop the write-back but not that read.

The cost: Alloy now has a `vault {}` block, so an Alloy allocation cannot
start while Vault is sealed or down, and that node's logs stop reaching
OpenObserve until it can. After a power cut, unseal Vault
(`just unseal_vault`) before expecting logs. Before this, log shipping did
not depend on Vault.

### Rotating the token

OpenObserve has no rotate and no delete for ingestion tokens (DELETE gets
405), so a rotation is a new name:

1. Change `"alloy"` to a new name, such as `"alloy-2"`, in both
   `terraform_data.openobserve_alloy_token` and
   `terraform_data.openobserve_otel_hostmetrics_token`, and apply the
   applications root. It creates the new token and patches it into both KV
   paths.
2. Wait until every Alloy and every `otel-hostmetrics` allocation has
   restarted: `nomad alloc status` shows a restart after the patch, and their
   logs show no 401.
3. Disable the old token from orangepi4a, with the root login on stdin:

   ```bash
   printf 'user = "root@lab.orangecluster.nl:%s"\n' \
     "$(vault kv get -mount=secret -field=password default/openobserve/root)" |
     ssh orangepi@192.168.2.29 curl -K - -fsS -X PATCH \
       -H "Content-Type:application/json" --data '{\"enabled\":false}' \
       http://127.0.0.1:5080/api/default/ingestion-tokens/alloy
   ```

## Prometheus's remote_write

Prometheus on ubuntu keeps scraping and stores everything itself. It also
remote-writes to `http://192.168.2.29:5080/api/default/prometheus/api/v1/write`
with Basic auth: username `prometheus`, which OpenObserve ignores, and an
ingestion token named `prometheus` as the password. The token takes the same
road as Alloy's: a placeholder at `default/prometheus/openobserve` from the
infrastructure root, minted and patched in by the applications root, rendered
into `secrets/openobserve_token` and read as `password_file`. Prometheus's job
may read `default/prometheus/*` and nothing else. The token gets
401 on PromQL queries, series, label values, search and the stream list
(spike:openobserve-metrics-dashboards/1).

A `write_relabel_configs` keep rule sends only the metric names the
OpenObserve dashboards and alerts query, within 3,000 live series
([ADR 0048](/decisions/0048-openobserve-gets-only-the-metrics-its-views-query-within-3-000-series.md),
which supersedes ADR 0047). The rule is one `keep` over `[__name__, job]`:
each alternative is `(names);job`, with `.*` for names kept from any job.
`http_requests_total` and `http_request_duration_seconds_bucket` are kept
only for `embark`, the one service whose panels chart them, and every `pg_*`
name only for the `postgres` job, since `postgres-exporter` scrapes the same
server. A `drop` over `[__name__, le]` after it thins
`SeaweedFS_s3_request_seconds_bucket` to `+Inf` and the bound nearest each of
0.1, 0.5, 1, 2.5, 5 and 10 seconds. It lists the bounds it removes, because
RE2 has no negative lookahead. Counted with those exact regexes before the
apply on 2026-12-09, the rule kept 78 names and 2,033 series
(spike:openobserve-service-dashboards/1 counted 4,828 by name alone).
OpenObserve stores each metric name as its own stream and lowercases the name
on ingest. PromQL does not lowercase a query
(spike:openobserve-metrics-dashboards/2). So the keep list is in Prometheus's
case (`SeaweedFS_*`, `node_memory_MemTotal_bytes`) and every panel and alert
writes the lowercased name. To chart or alert on a new metric, add it to both,
or `cli/tests/test_openobserve_dashboards.py` fails. The alerts added 11
names. A recount late on 2026-12-09 came to 1,589 series, 54 more than the
rule before them counted at the same moment.

Remote_write metadata skips the keep rule. Sent, it made OpenObserve create
an empty stream for every metric Prometheus knows: 2,033 streams, 2,026 of
them empty, on the first apply (2026-12-09). So `metadata_config.send` is
false, which `cli/tests/test_openobserve.py` pins, and the empty streams were
deleted by hand.

While OpenObserve is down, Prometheus queues and retries, and scraping goes
on (spike:openobserve-metrics-dashboards/3). While the placeholder stands,
OpenObserve answers 401 and Prometheus drops those batches.

## Firewall

`openobserve` in the applications root admits all six node addresses to
5080, because Alloy runs on every node and exports from each. A node missing
from the list drops its spans with no error, and
`cli/tests/test_openobserve.py` fails if one goes missing.
`192.168.2.47` is also Prometheus's node, which scrapes `/metrics` there.
`192.168.2.30` is HAProxy's node too, and that same rule is what lets the
edge reach the UI. OpenObserve calls Dex through the edge on 443, so it needs no rule of
its own.

## Dashboards

Trace dashboards are JSON files in
`deployments/applications/openobserve/dashboards/`, one OpenObserve v8
dashboard each. `terraform_data.openobserve_dashboards` in the applications
`services.tf` runs `scripts/openobserve_push_dashboards.sh` on every apply,
because OpenObserve keeps dashboards in its own database: a UI edit or a wiped
volume changes nothing Terraform can see. The script opens the same tunnel and
root login as the mint script, puts every file in the folder `lab`, and finds
each dashboard by exact title, since POST mints its own id and titles need not
be unique (spike:tempo-to-openobserve/4). It creates a missing dashboard,
leaves alone one whose stored values match every value the file sets, and
otherwise PUTs with the current `hash`. Every PUT changes the hash, so it does
not PUT an unchanged one. Two dashboards with one title stop the apply.
A UI edit lasts until the next apply.

`Cluster Overview`, `Nomad` and `SeaweedFS` rebuild the Grafana dashboards of
the same name, removed on 2026-12-11, with
PromQL panels (`queryType: "promql"`, `stream_type: "metrics"`, the metric as
`stream`). Nomad's description names the Grafana panels it left out: those
for which Nomad emits no series. They have no template variables, so they show
every job and node.

Seven more rebuild the metric panels of Grafana's former service dashboards:
`Embark`, `Ingress`, `NATS`, `Node Detail`, `OpenViking`,
`PostgreSQL` and `Application Services`. They keep the
panels that say whether a service is up, how much traffic it serves, how much
fails, how slow it is and how full it is, and each description names every
Grafana metrics panel left out and why.

`agentgateway` (`agentgateway.json`) charts the LLM gateway, with panels by caller and
by provider key. It replaced the `Bifrost` dashboard.

`Local LLM (oMLX)` (`omlx.json`) came after Grafana, so no Grafana panel
backs it. It charts the operator's LAN LLM server, which agentgateway calls
provider `local`, from the `omlx` scrape job: up and ready, loaded models,
active and waiting requests, request and token rates, cache efficiency,
prefill and generation speed, model memory and per-model usage. oMLX runs
outside Nomad, so it has no log panel.

`Cluster maintainer` (`cluster-maintainer.json`) charts the tasks of the three
agents with a port on [the RISC-V board](/nodes/orange-pi-rv2.md), from the
`cluster_maintainer` scrape job. `Node Detail` got its `Time since start` panel
on 2026-12-27. Until then no boot time reached OpenObserve, and the
diagnostician said that a node had not restarted when it had.

Every Grafana Loki panel had a same-titled SQL panel (`queryType: "sql"`,
`stream_type: "logs"`) on the `nomad` or `journal` stream, in the same-named
file. `Logs` rebuilds Grafana's Logs Explorer with six of its eight panels.
It leaves out "Live tail" and "Error tail", because OpenObserve's Logs page
tails and searches. A logs panel is a table of the newest 100 lines. A rate is
`count(*)` per `histogram(_timestamp)` bucket, so it reads lines per bucket,
not per second. Two forms are required (spike:openobserve-log-dashboards/2).
An error match is `regexp_like(body, '(?i)\b(error|...)\b')`, because
`re_match` with `\b` matches nothing in v1.2.0. A fixed window is
`to_timestamp_micros(_timestamp) >= now() - interval '5 minutes'`, because a
bare `_timestamp` comparison is HTTP 400. Every dashboard with a log panel
opens on the last hour, which keeps memory far below the limit described
above. `cli/tests/test_openobserve_dashboards.py` pins the titles, the two
forms and the 1-hour default.

`OpenViking traces` rebuilds the five TraceQL panels of the old trace store in
SQL on the `default` traces stream. Dotted span attributes become underscored
columns, and integer attributes arrive as strings, so the averages `CAST` them
(spike:tempo-to-openobserve/1). `duration` is in microseconds.

## Alerts

Cluster alerts are OpenObserve PromQL alerts, plus two SQL log alerts for
the backups, JSON files in
`deployments/applications/openobserve/alerts/`
([ADR 0050](/decisions/0050-openobserve-alerts-are-json-files-in-git-pushed-on-every-apply-and-send-to-telegram.md)).
`cluster-health.json` evaluates every minute and `retrieval-quality.json`
every five, 31 alerts in all: 20 with the names Grafana's rules had, and eleven
that came after. `ClusterMaintainerDown` fires when an agent on the RISC-V
board has been unreachable for 5 minutes. `HermesDown` fires when a group of
the jobs `hermes` or `hermes-runtime` has not run for 5 minutes. `AlloyDown`
fires when a Nomad client is up but has reported no memory for a task called
`alloy` for 10 minutes. `LocalModelProviderDown` fires when the `omlx` scrape
fails or oMLX reports itself down or not ready for 5 minutes. Three read
OpenViking's [task queues](/components/openviking-service.md#task-queues).
`backups.json` holds the only two SQL alerts, `BackupPostgresMissed` and
`BackupS3Missed`. They run hourly over 26 hours of the `nomad` log stream and
fire on zero rows, with trigger `operator "<", threshold 1`. `count(*)`
without HAVING always returns a row and would never fire
(spike:backup-missed-alert/1). Each run costs under 0.5 s and about 30 MiB
(spike:backup-missed-alert/2).
`terraform_data.openobserve_alerts` runs
`scripts/openobserve_push_alerts.sh` on every apply. It pushes the
template and destination from `telegram.json` and from `diagnostician.json`, then
each alert. The `telegram` destination POSTs JSON to the Telegram Bot API through OrangeClusterAlertBot,
with the token read from Vault at `default/alerting/telegram` and the chat from
`var.telegram_alert_chat_id`. Each message reads
`[OpenObserve] [firing] NodeDown` and then the alert's `description`, which
holds its severity, component and the text of its Grafana original, with each
series' labels filled in.

Each `[critical]` alert has a second destination, `diagnostician`
([ADR 0077](/decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md)).
It POSTs an A2A `SendMessage` to the job's own gateway proxy on
`127.0.0.1:18080`, which adds OpenObserve's Vault token, and agentgateway passes it
to the [cluster maintainer's](../../applications/cluster-maintainer/README.md)
diagnostician. That one answers at once and reports through
[Hermes](/components/hermes.md).

- **`telegram` stays first.** OpenObserve calls the destinations in order and
  waits over 900 seconds for each (spike:alerts-trigger-diagnosis/3).
- **A failed second destination is not tried again** when Telegram took the alert.
  The alert then gets no diagnosis until it repeats
  (spike:alerts-trigger-diagnosis/2).
- **A recovered alert calls both too**, with its labels unfilled. Only
  `{alert_status}` tells it apart.
- **A `"`, a backslash or a line break in a description breaks the JSON** of both
  templates. The same characters in a label's value are escaped.

The traps (spike:openobserve-alerts/1, /3, /6, /7, /8):

- Alert names are not unique, so the push finds each by exact name among
  `?alert_name_substring=` results and fails on two.
- A PUT of an unchanged alert resets its silence window and a firing alert
  notifies again, so the push PUTs only when the stored alert differs.
- `trigger_condition.frequency` counts minutes, and `silence: 0` notifies on
  every evaluation. Critical PromQL alerts repeat after 30 minutes and
  warnings after 240. The two backup alerts check hourly and repeat after
  1440.
- Creating an alert on a stream that does not exist returns 404, so every
  PromQL alert names `stream_name: up` whatever its query reads. The backup
  alerts are SQL and name the `nomad` log stream they query.
- A label a series lacks prints as the literal `{label}`, and
  `context_attributes` are not expanded.
- A dead Prometheus cannot remote-write `up = 0`. `PrometheusDown` fires on
  the absence of `up{job="prometheus"}` for 5 minutes, and `ScrapeJobMissing`
  and `HAProxyDown` stay quiet while it is absent.

Grafana's rules stopped when Grafana was removed on 2026-12-11
([ADR 0052](/decisions/0052-remove-grafana-without-a-soak-openobserve-is-the-only-dashboard-and-alert-ui.md)).
The operator writes the token at `default/alerting/telegram`
by hand. After rotating it, run an applications apply so the push sends it to
OpenObserve.

### What watches OpenObserve

When OpenObserve is down every alert in it stops, so the periodic batch job
`openobserve-watcher` checks it from jetson-orin-nano every five minutes.
`services/openobserve-watcher/check.sh` curls
`http://192.168.2.29:5080/healthz`, and a check fails when no 2xx comes back
within 10 seconds after two retries. The job posts to the same chat through
OrangeClusterAlertBot only when the result changes: `[watcher] OpenObserve
is down` once, then `[watcher] OpenObserve is back` once. The last result,
`up` or `down`, is a file on the `openobserve_watcher_state` host volume. A
missing file reads as `up`, and the file changes only after Telegram accepts
the message, so a failed send is tried again on the next run. A missed
message is never repeated, and an OpenObserve redeploy that spans a check
sends both messages.

The job cannot read `default/alerting/telegram`, so `secrets.tf` copies the
bot token to `default/openobserve-watcher/telegram` with `data_json_wo`
from an ephemeral read, and the token never enters state. After rotating the
token, bump `data_json_wo_version`. A Nomad template writes the token into a
curl config file under `secrets/`, so it never reaches a command line. The
watcher does not catch a lab-wide outage: with firebat down no Nomad server
launches it.

After the first apply on 2026-12-09 all 32 alert queries returned
`status: success` from OpenObserve's PromQL endpoint, none firing. Probes
showed `unless` and `or on() vector(0)` evaluate as in Prometheus, and
`absent_over_time` keeps the selector's `job` label, so ScrapeJobMissing can
name the missing job. A second push logged "is up to date" for every alert,
the template and the destination. `PATCH /api/v2/default/alerts/{id}/trigger`
sends an alert by hand, which is how to test the Telegram path.

## Disk

`ZO_DISK_CACHE_MAX_SIZE` is 4096 MB. Unset, OpenObserve lets its disk cache
take half the free space of the volume, up to 500 GB, and the mkdir plugin's
`capacity_max` does not limit a directory on `/`, the disk SeaweedFS stores
every bucket on.

## Tests

`cli/tests/test_openobserve.py` pins the Enterprise image by digest alone,
telemetry on, OpenFGA on loopback, the node, local mode, the
retention, the absence of any static key, the HTTPS STS endpoint, the host
volume's node, the role's trust and the root password's path through Vault.
It also pins the firewall's five callers and runs the mint script against
stand-ins for `vault`, `ssh` and `curl`: the token is created only when
absent, the health wait gives up, and no secret reaches a command line.
`cli/tests/test_openfga.py` pins OpenFGA's loopback listeners, the playground
off, the Postgres datastore from Vault, the prestart migrate and the order
of the two jobs.
`cli/tests/test_openobserve.py` also pins Prometheus's remote_write, its
token's path through Vault and the keep rule's case.
`cli/tests/test_openobserve.py` also pins AI off: `O2_AI_ENABLED=false`, no
agent job, firewall entry or agent wiring, no agent secret name anywhere in
`deployments/`, and the kept secret and its two Vault writes.
`cli/tests/test_openobserve_dashboards.py` pins the metrics dashboards'
PromQL shape, a twin or a named reason for every Grafana metrics panel in the
frozen copy `cli/tests/fixtures/grafana_parity.json`,
lowercase metric names, the keep list equal to the names they chart, the
job-scoped keep and the `le` drop, no panel on a name without live series, and
no template variables. It
also pins the five trace panels' SQL, the push
on every apply, and runs the push script against a fake API: create, leave
alone, replace with the current hash and refuse a duplicate title.
`cli/tests/test_openobserve_agent_mapping.py` pins the agent mapping's four
keys and its push on every apply, and runs the push script against a fake API:
a PUT of the whole file on a fresh, missing or differing mapping, none on a
match, and no root password on a command line.
`cli/tests/test_openobserve_tool_calls.py` pins the tool-call pipeline's
schedule and the SQL's row, its arguments and result, and runs the push
against the same fake: the realtime pipeline, then its functions deleted
before the POST with
`start_at`, a PUT only for what differs, none on a match, and a failure on two
pipelines with one name. Its `docker` test, left out of the default run, runs
the SQL on a local OpenObserve at the production digest over invented spans,
checks the rows, and checks the server stores the pipeline as the push sends
it.
`cli/tests/test_openobserve_providers.py` pins the provider files, their
push on every apply, the sidecar task and `ZO_SSRF_ALLOW_LOOPBACK`, and
OpenFGA's preshared key in both jobspecs and Vault. It runs the push script
against a fake API and a fake model list: create when missing, PUT by id
when present, no second provider, `availableModels` equal to the catalog's
sorted `ollama/` ids, a failed push on an empty catalog, a catalog without the
default model or a failed catalog call, and the root password kept off command
lines and output.
`cli/tests/test_openobserve_dataset_feeder.py` runs the feed script against a fake
OpenObserve and the login script against stand-ins for its commands.
`cli/tests/test_openobserve_evals.py` pins the eval files (one of each kind for
viking_search, and the guard files against the prototype's `questions.json`,
names for references, no ids), the push on every apply after the providers
push, and the evals README. It runs the push against a fake API that bumps a
version on every PUT: create with ids resolved, nothing on a second run, adopt
by name, re-point a scorer after its score config changes, never activate an
active job, and refuse an unknown operator, name, provider, template or
changed `dataType` before any write.
`cli/tests/test_hermes_gateway_session.py` loads Hermes's model-provider plugin from
the jobspec and pins the session header and the profile's settings.
`cli/tests/test_alloy.py` pins the KV placeholder, the `secrets/` file, the
restart on change, and that the batch processor feeds OpenObserve only.
`cli/tests/api/test_haproxy.py` checks that the edge sends the UI host to
OpenObserve's 5080 on orangepi4a, and that no job, KV path, firewall rule or
redirect URI of the removed proxy remains.

Related: [the HAProxy edge](/components/edge-proxy.md),
[SeaweedFS](/components/seaweedfs.md),
[orangepi4a](/nodes/orangepi4a.md).
