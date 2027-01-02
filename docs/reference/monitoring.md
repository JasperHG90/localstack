---
description: Who can reach Prometheus, where alerts go, how to send traces and where to read them and the logs in OpenObserve, and what `localstack monitor` shows.
stale_after: 2027-01-19
sources:
  - resource: deployments/infrastructure/services.tf
  - resource: deployments/infrastructure/services/alloy.hcl
  - resource: deployments/infrastructure/services/alloy/nomad_alloc_targets.py
  - resource: deployments/infrastructure/services/otel-hostmetrics.hcl
  - resource: deployments/infrastructure/services/otel-hostmetrics/config.yaml
  - resource: deployments/applications/services/otel-postgres/config.yaml
  - resource: deployments/infrastructure/services/prometheus.hcl
  - resource: deployments/infrastructure/services/prometheus/prometheus.yml
  - resource: deployments/applications/openobserve/dashboards
  - resource: scripts/openobserve_push_dashboards.sh
  - resource: deployments/applications/openobserve/alerts
  - resource: scripts/openobserve_push_alerts.sh
  - resource: applications/cluster-maintainer/internal/diagnostician/alerts.go
  - resource: deployments/applications/openobserve/gen_ai/agent_mapping.json
  - resource: deployments/applications/openobserve/gen_ai/model_pricing.json
  - resource: scripts/openobserve_push_genai_settings.sh
  - resource: deployments/applications/openobserve/gen_ai/tool_calls.sql
  - resource: deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json
  - resource: deployments/applications/openobserve/cross_links.json
  - resource: cli/src/localstack_cli/commands/monitor.py
---

# Monitoring stack

## Who can reach the monitoring stack

Prometheus is reachable only from inside the cluster. It serves its query API
with no authentication, so there are two barriers rather than one: its
firewall rule admits only the callers that need it, and it is not routed
through the edge proxy. Going to `192.168.2.47:9090` from an ordinary LAN
device fails, and so does asking HAProxy for it.

**You read the data in OpenObserve.** It holds the logs, the traces and the
metrics its dashboards and alerts query, at
`https://openobserve.lab.orangecluster.nl`, where "Login with SSO" signs you
in through Vault. Grafana, which
used to front them, was removed on 2026-12-11, and so was Loki, the log store
beside it. Prometheus's own UI is reachable only through an SSH tunnel to the
node.

| Service | Port | Who may connect |
|---|---|---|
| Prometheus | 9090 | `192.168.2.47` (the same node, which the SSH tunnel dials from) and `192.168.2.30` (the edge, which routes nothing to it) |

Prometheus scraping needs no inbound rule. It dials outward to its targets.

Why it is not routed through the edge proxy is in
[Why monitoring is not behind the edge](../explanation/why-monitoring-is-not-behind-the-edge.md).
To reach Prometheus itself, see
[How to reach Prometheus directly](../how-to/reach-prometheus-directly.md).

## Retrieval quality has its own page

Two OpenObserve dashboards cover the retrieval stack: "Embark" for the models
and "OpenViking" for live retrieval. The alerts that go with them are in
`deployments/applications/openobserve/alerts/retrieval-quality.json`.

How to read them is in [Retrieval quality](retrieval-quality.md), and what to
do when one fires is in
[How to respond to a retrieval-quality alert](../how-to/respond-to-a-retrieval-quality-alert.md).

## Where alerts go

OpenObserve sends every alert to one Telegram chat: the operator's private
chat with **OrangeClusterAlertBot**. Each message starts with
`[OpenObserve]`. The alerts are JSON files in
`deployments/applications/openobserve/alerts/`, and every apply of the
applications root pushes them with `scripts/openobserve_push_alerts.sh`. That
script reads the bot token from Vault KV2 at `default/alerting/telegram` and
the chat id from the applications root's `telegram_alert_chat_id` variable,
set in its `vars/prod.tfvars`. An alert edited in the OpenObserve UI goes back
to its file on the next apply.

A critical alert also starts a diagnosis. Some minutes after the alert, Hermes
sends you a message in its own chat, "Diagnosis of what OpenObserve raised",
with the alerts it covers, a likely cause and a next step. It can end with a
component whose update may help, and the words to start that update with.

| Rule | Value |
|---|---|
| Alerts that start one | those whose text starts with `[critical]`, when they fire |
| Wait for other alerts, which join the same diagnosis | 2 minutes |
| The same alert, for the same node or job, starts another | after 4 hours |
| Diagnoses at once | one, of at most 8 minutes |

Hermes does not keep the diagnosis in its chat history, so it cannot answer a
question about it. Ask Hermes what is wrong instead, and it gets a new diagnosis.
None comes when the gateway or the cluster maintainer's board is down while the
alert fires. When one fails, the message says so.

When OpenObserve itself is down, its alerts stop. The periodic job
`openobserve-watcher` checks it every five minutes and posts
`[watcher] OpenObserve is down` and `[watcher] OpenObserve is back` to the
same chat. It reads a write-only copy of the token at
`default/openobserve-watcher/telegram`.

Hermes uses a different bot, **@OrangeHermes**, with a different token, at
`default/hermes/telegram`. Terraform writes neither value. Both are
hand-managed in Vault, so pointing alerts at another bot means editing the
Vault secret. OpenObserve keeps the old token until the next apply of the
applications root pushes the new one. The watcher's copy changes only when you
also bump `data_json_wo_version` in `deployments/applications/secrets.tf`
before that apply.

Two separate things scope this bot, and each has its own enforcer.

**Outbound is the chat id.** With this bot's token OpenObserve and the watcher
write to that one chat only, so nobody but the operator gets its messages. This
is the half the repo controls: the applications root's
`telegram_alert_chat_id` variable.

**Inbound is the missing listener.** Nothing calls `getUpdates` and no webhook
is registered for this token, so anything sent to the bot is read by nothing.
Anyone who knows the bot's @username can still open a chat and type at it.
BotFather has no setting that stops them: Telegram's bot documentation states
that all bots must be able to process direct messages. What BotFather does
control is groups, and group joins were turned off on 2026-09-06, so the bot
cannot be added anywhere the operator did not put it. Nothing in this repo can
notice that setting being flipped back, so check BotFather rather than trust
this line.

One more condition decides whether anything arrives at all.

**A bot cannot start a conversation, so you must message it first.** A new
alert bot delivers nothing until the operator presses Start on it. Telegram
answers `403 Forbidden` with `bot can't initiate conversation with a user`.
Alerts fire normally in the UI and nothing arrives. This is the step the next
bot swap will trip over.

## Sending traces

Send traces to Alloy. It runs an OTLP receiver on every node, bound to
loopback, and forwards what it gets to OpenObserve at
`192.168.2.29:5080`, the cluster's only trace store:

```
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4319   # gRPC
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4320   # HTTP
```

A workload that exports to Alloy never learns where OpenObserve is, so moving
it does not mean redeploying the workload. Alloy forwards traces
only. Logs still go to stdout, where Alloy picks them up. embark and
OpenViking export this way. Nothing off the node can reach the loopback
receiver, so it needs no firewall rule.

Traces and logs cross-link in both directions once an app emits a `trace_id`
on its log lines:

- From a log line to the trace: in OpenObserve's `nomad` stream, a
  line's `trace_id` is its own column. Open the line, open the menu on its
  `trace_id` field and pick "Open trace". The "View Trace" button works only after
  you pick `default` in the list beside it: it starts on `_evaluator`, where
  OpenObserve keeps its own eval runs, and then says "Trace not found".
- From a span to the logs: search the `nomad` stream for
  `trace_id='<the trace id>'`. The span's own "View Logs" button does not work
  here and always says "No correlated logs found". For a prompt, click its row on
  the `LLM guard` dashboard and pick "Open its logs".

OpenObserve keeps traces and logs for 30 days, so a trace and the logs that
reference it expire together.

To send a test span and find it in the UI, see
[How to send traces to OpenObserve](../how-to/send-traces-to-openobserve.md).

## Logs in OpenObserve

Alloy sends every log line it ships to OpenObserve, into two log streams.
Each label Alloy attaches is a column, and the line is in `body`.

| Stream | Source | Columns to filter on |
|---|---|---|
| `nomad` | Nomad task stdout and stderr | `host`, `task`, `nomad_job`, `alloc_id`, `stream` |
| `journal` | journald on each node, and the files in `/opt/nomad/log` on `hermes-macbook`, which have no `level` | `host`, `unit`, `nodename`, `level` |

Retention is 30 days. Loki also held these lines until it was removed on
2026-12-11, and its copy was deleted with it.

`nomad_job` is the Nomad job that ran the task, so it tells apart tasks that
share a name, such as the two `oauth2-proxy` tasks. The `nomad-allocs` task
in the Alloy job lists its node's allocations every 10 seconds, so a new
allocation's lines carry `nomad_job` within about 25 seconds. Lines read
before that, or in the first moments after Alloy restarts, ship without it.

The "Logs" dashboard in the `lab` folder charts log volume overall, by task
and by host, errors per task, and the 20 noisiest journald units and Nomad
tasks. To tail and search, use OpenObserve's Logs page. In every OpenObserve
dashboard, a logs panel shows the newest 100 lines, and a rate counts lines
per minute or per five minutes. Dashboards with log panels open on the last
hour.

## Trace dashboards and the trace alert

Trace dashboards are in OpenObserve, in the folder `lab`. "OpenViking traces"
shows the keyword and diversity pass outcomes, pgvector p95 by operation, and
the average keyword hits and rows per search.

Each dashboard in `lab` is a JSON file in
`deployments/applications/openobserve/dashboards/`. Every apply of the
applications root runs `scripts/openobserve_push_dashboards.sh`, which
creates a missing dashboard and overwrites one that differs from its file. An
edit made in the UI lasts until the next apply. To keep one, export the
dashboard as JSON, save it over the file and apply. Titles in the folder must
be unique, or the apply fails.

`OpenObserveTraceIngestFailing` warns when OpenViking served retrievals in
the last 30 minutes but OpenObserve stored no spans, or when OpenObserve
counted ingest errors. Prometheus scrapes OpenObserve's `/metrics` for it, as
the `openobserve` job.

## LLM agents and sessions

OpenObserve's LLM section lists each caller of agentgateway as an agent, by its
name (hermes, openviking and the rest). The name comes from the agent
mapping in `deployments/applications/openobserve/gen_ai/agent_mapping.json`,
which every apply of the applications root pushes with
`scripts/openobserve_push_genai_settings.sh`. A mapping edited in the UI goes
back to the file on the next apply. Calls made before the first push have no
agent, and a new agent shows up tens of seconds after its first call.

Each call counts once: agentgateway sends one span with LLM fields per call.

Its Sessions view groups Hermes chats and Claude Code launches, and the agent
filter finds them with their tokens. Hermes sends its session id with every
call. Claude Code sends its own, so it needs no set-up beyond
[connecting it](../how-to/connect-claude-code-to-agentgateway.md).
Hermes's title calls and OpenViking's calls belong to no session.

A session's Tool calls figure and its Tool Hotspots show one call per tool
result that went back to the model, for Hermes and Claude Code alike. A call
that was refused or failed still counts, with the error as its result. A call
whose result never went back, because the session ended, does not count, and a
caller that resends the same results counts them twice, which is rare. Each
tool call shows in the session's trace as an `execute_tool` span under the
`chat` span that sent its result back, with no tokens, cost or duration, about
10 minutes after that. Its tool card shows the call's arguments and result. The
rows come from the `tool_calls` scheduled pipeline, which runs
`deployments/applications/openobserve/gen_ai/tool_calls.sql` every minute and
which every apply pushes with the same script. Only spans stored after its
first push get them. To check, open a session in which the agent used a tool
more than 10 minutes ago: its Tool calls figure is above 0 and Tool Hotspots
names the tools.

Models with no per-token cost, the Ollama Cloud models, embark's `embedding` and
`reranker` and the two models on the Mac, are priced at $0 by
`deployments/applications/openobserve/gen_ai/model_pricing.json`, which the same
script pushes on every apply. It also prices every version of Typesafe's Jev at
$0.042 per million input tokens with free output, because OpenObserve has no
price for it. The numbers in the file are per token. A model missing from the
file shows as unpriced: when Ollama Cloud or the Mac starts serving a new model,
add an entry for it, with its `match_pattern` built as the others are, and
apply. Gemini keeps OpenObserve's built-in prices. Spans stored before a push
keep their old status.

## Metrics dashboards in OpenObserve

"Cluster Overview", "Nomad", "SeaweedFS", "Embark", "Ingress",
"NATS", "Node Detail", "OpenViking", "PostgreSQL" and
"Application Services" are also in OpenObserve's `lab` folder, rebuilt from
the Grafana dashboards removed on 2026-12-11. "agentgateway" charts the LLM
gateway by caller, model and provider key. "Local LLM (oMLX)" charts the
LAN LLM server agentgateway calls provider `local`, and the alert
`LocalModelProviderDown` fires when it has been down or not ready for 5
minutes. The service dashboards keep the
panels that show whether a service is up, its traffic, its errors, its
latency and how full it is. Each dashboard's description names the Grafana
panels it left out and why. The dashboards have no filters: they chart every
job, node, proxy, stream and database.

Four alerts watch agentgateway. `AgentgatewayDown` fires when Prometheus cannot
reach it, and `AgentgatewayProviderDown` when every call on one provider key
fails for 10 minutes. `AgentgatewayOllamaKeyIdle` warns when one of the two
Ollama keys answered nothing in an hour while the other did, which is how a
dead key shows, because the gateway skips it. `AgentgatewayMemoryHigh` warns at
80% of its memory limit.

"Cluster maintainer" charts the [cluster
maintainer's](../how-to/ask-the-cluster-maintainer.md) tasks by caller, how many
failed and how long they took. It also charts the maintainer's own work, the
weekly check included, and the reports on it. `ClusterMaintainerDown` fires when
Prometheus cannot reach one of its three agents with a port for 5 minutes. Their
board is in "Node Detail" as `orange-pi-rv2`, and the alerts on nodes, such as
`NodeDown`, cover it.

`HermesDown` fires when a group of the jobs `hermes` or `hermes-runtime` has not
run for 5 minutes. It uses the count that Nomad's server keeps, so it also fires
when the MacBook is off. Hermes also delivers its diagnosis, so that message
arrives only if Hermes is back within an hour. The alert itself does not need Hermes.

`AlloyDown` warns when a Nomad node is up but has run no Alloy for 10 minutes,
and names the node. That node's logs and traces do not reach OpenObserve, so an
alert that reads logs, such as `BackupS3Missed`, can fire although nothing else
is wrong. Run `nomad job eval alloy` to have Nomad place it again, or
`nomad job eval macbook-observability` when the node is `hermes-macbook`.

Prometheus remote-writes to OpenObserve only the metric names these dashboards
and the OpenObserve alerts query, within 3,000 live series. The keep rule in
`deployments/infrastructure/services/prometheus/prometheus.yml` lists them. Embark's HTTP
metrics come only from Embark, PostgreSQL's only from the `postgres` job, and
the SeaweedFS latency histogram keeps seven of its bounds, so a
p95 there is coarse. Any other metric is in Prometheus only, so query it
through the SSH tunnel. OpenObserve stores metric names in lowercase, so a
PromQL query there writes `node_memory_memtotal_bytes`, not
`node_memory_MemTotal_bytes`. To chart a new metric, add its name to the keep
rule in Prometheus's spelling and its panel to the dashboard file, then apply
both roots. Data starts at that apply.

The Nomad dashboard has no "Raft leader last contact", "Failed allocs
(last)" or "Memory cache per task" panels, because Nomad emits none of those
metrics. "Restarts" and "OOM kills" stay empty until a task restarts or is
OOM-killed.

## Infra > Hosts in OpenObserve

OpenObserve's Infra > Hosts page lists every node by its Nomad name with CPU,
memory, disk, load and network. The `otel-hostmetrics` system job sends six
metrics for it: `system_cpu_time`, `system_cpu_load_average_15m`,
`system_memory_usage`, `system_memory_utilization`, `system_filesystem_usage`
and `system_network_io`, and nothing else. On `hermes-macbook`, the job
`macbook-observability` sends the same six.

## Infra > Databases in OpenObserve

OpenObserve's Infra > Databases page lists the cluster's Postgres with
namespace `openviking` and the statements OpenViking runs, with call counts.
OpenViking is the only service that sends the database spans this page needs,
so other databases on the same Postgres do not appear. Statements show
placeholders, never parameter values. The list refreshes every 15 minutes,
with the latest spans shown live in between. Filter on Database=`firebat`:
rows under `192.168.2.30` are from before the rename and age out.

The Metrics tab shows `firebat`'s Database load, Connections, Cache hit ratio
and Deadlocks, sampled every 60 seconds by the `otel-postgres` job, beside
firebat's CPU, memory and network. Server-side top queries are not collected.

## `localstack monitor`, and what it is not

`localstack monitor` is a terminal panel showing four things: Vault's seal
state, node status, per-job allocation health, and failing Consul checks. It
answers "is the cluster fine and is my job running" without opening a
browser.

It is not part of this stack and does not overlap with it. No metrics, no
charts, no history, no logs, no alerting. Current control-plane state only,
read from the Nomad, Vault and Consul APIs. Everything else
is OpenObserve's job.

Each source is fetched on its own with its own timeout, so a sealed Vault
degrades one panel instead of hanging the screen. A fetch that fails keeps
the last value and marks it stale. `q` quits, `r` refreshes now.

```bash
localstack monitor                # refresh every 5 seconds
localstack monitor --refresh 20   # slower
localstack monitor --refresh 0    # only when you press r
```

Run `localstack login` first. The command exits without a session, because
the Nomad reads need the token it brokers.

It reads its addresses from `VAULT_ADDR`, `NOMAD_ADDR` and
`CONSUL_HTTP_ADDR`. Point them at the edge:

```
VAULT_ADDR=https://vault.lab.orangecluster.nl
NOMAD_ADDR=https://nomad.lab.orangecluster.nl
CONSUL_HTTP_ADDR=https://consul.lab.orangecluster.nl
```

Those work from the LAN and over tailscale. They do not depend on the
plaintext ports 4646, 8200 and 8500, which are still open to the LAN.

The seal-state and Consul reads need no token, so those two panels work for
anyone. The node and job panels need a Nomad token carrying `list-jobs` and
`node:read`.

`localstack login` brokers a second Nomad credential, `nomad/creds/manage`,
for exactly this: `nomad/creds/deploy`'s policy grants neither `list-jobs`
nor `node:read`, so the node and job panels read through `manage` instead.
A denial still names the capability it is missing rather than showing an
empty table, which is the designed behavior for a genuine policy gap.
