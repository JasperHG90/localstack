---
description: Who can reach Prometheus, Loki, Tempo and Grafana, where alerts go, how to send traces and where to read them and the logs in OpenObserve, and what `localstack monitor` shows.
stale_after: 2027-01-19
sources:
  - resource: deployments/infrastructure/services.tf
  - resource: deployments/applications/services.tf
  - resource: deployments/infrastructure/services/grafana.hcl
  - resource: deployments/infrastructure/services/grafana/alert-rules.yaml
  - resource: deployments/infrastructure/services/alloy.hcl
  - resource: deployments/infrastructure/services/alloy/nomad_alloc_targets.py
  - resource: deployments/infrastructure/services/otel-hostmetrics.hcl
  - resource: deployments/applications/services/otel-postgres/config.yaml
  - resource: deployments/infrastructure/services/prometheus.hcl
  - resource: deployments/infrastructure/services/grafana/nomad.json
  - resource: deployments/applications/services/tempo.hcl
  - resource: deployments/applications/openobserve/dashboards
  - resource: scripts/openobserve_push_dashboards.sh
  - resource: deployments/applications/openobserve/alerts
  - resource: scripts/openobserve_push_alerts.sh
  - resource: deployments/applications/openobserve/gen_ai/agent_mapping.json
  - resource: deployments/applications/openobserve/gen_ai/model_pricing.json
  - resource: scripts/claude_bifrost_session.sh
  - resource: scripts/openobserve_push_genai_settings.sh
  - resource: cli/src/localstack_cli/commands/monitor.py
---

# Monitoring stack

## Who can reach the monitoring stack

Prometheus, Loki and Tempo are reachable only from inside the cluster. All
three serve their query APIs with no authentication, so there are two barriers
rather than one: their firewall rules admit only the callers that need them,
and none is routed through the edge proxy. Going to `192.168.2.47:9090`,
`192.168.2.47:3100` or `192.168.2.47:3200` from an ordinary LAN device fails,
and so does asking HAProxy for them.

**You read all three through Grafana.** Its Explore view queries the
Prometheus, Loki and Tempo datasources, which dial `192.168.2.47` directly
from the same node. Grafana requires a login, so it is the authenticated front
door to data that has no authentication of its own. That login is Vault SSO.
See [How to sign in to Grafana](../how-to/sign-in-to-grafana.md).

| Service | Port | Who may connect |
|---|---|---|
| Prometheus | 9090 | `192.168.2.47` (Grafana's datasource on the same node) and `192.168.2.30` (the edge, which routes nothing to it) |
| Loki | 3100 | all five node addresses, because Alloy is a `system` job and ships from every node |
| Tempo | 3200 | `192.168.2.47` (Grafana) and `192.168.2.30` (the edge) |
| Tempo OTLP | 4317, 4318 | all five node addresses, since any workload may export traces |
| Grafana | 3000 | `192.168.0.0/16` and `100.64.0.0/10` |

Grafana requires a login, so it keeps its LAN and tailnet reach on port
3000.

Prometheus scraping needs no inbound rule. It dials outward to its targets.

Why none of them is routed through the edge proxy is in
[Why monitoring is not behind the edge](../explanation/why-monitoring-is-not-behind-the-edge.md).
To reach Prometheus or Loki without Grafana, see
[How to reach Prometheus or Loki directly](../how-to/reach-prometheus-or-loki-directly.md).

## Retrieval quality has its own page

Three dashboards cover the retrieval stack: `/d/localstack-embark` for the
models, `/d/localstack-openviking` for live retrieval, and
`/d/localstack-retrieval-quality` for whether the models are still as good as
they were. The last one reads `driftwatch`, a daily canary, and the alerts
that go with it are the `retrieval-quality` group in
`deployments/infrastructure/services/grafana/alert-rules.yaml`, with an
OpenObserve copy in
`deployments/applications/openobserve/alerts/retrieval-quality.json`.

How to read them is in [Retrieval quality](retrieval-quality.md), and what to
do when one fires is in
[How to respond to a retrieval-quality alert](../how-to/respond-to-a-retrieval-quality-alert.md).

## Where alerts go

Grafana sends every alert to one Telegram chat: the operator's private chat with
**OrangeClusterAlertBot**. The contact point is provisioned from
`deployments/infrastructure/services/grafana.hcl`, which reads the bot token
from Vault KV2 at `default/grafana/telegram` and the chat id from the
`telegram_alert_chat_id` variable.

OpenObserve sends the same alerts, except Tempo's three, through the same bot
to the same chat. Each of its messages starts with `[OpenObserve]`, so you can
tell it from Grafana's. The alerts are JSON files in
`deployments/applications/openobserve/alerts/`, and every apply of the
applications root pushes them with `scripts/openobserve_push_alerts.sh`. That
script reads the same token from `default/grafana/telegram` and the chat id
from the applications root's own `telegram_alert_chat_id` variable, which you
set in its `vars/prod.tfvars` to the same value as the infrastructure root's.
Grafana keeps sending until its alerts are retired, so expect two messages for
one problem until then. An alert edited in the OpenObserve UI goes back to its
file on the next apply.

Hermes uses a different bot, **@OrangeHermes**, with a different token, at
`default/hermes/telegram`. Terraform writes neither value. Both are
hand-managed in Vault, so pointing alerts at another bot means editing the
Vault secret. Grafana picks the new token up by itself: the contact point
template renders it straight from Vault and restarts the task when it changes.
OpenObserve does not: it keeps the old token until the next apply of the
applications root pushes the new one.

Two separate things scope this bot, and each has its own enforcer.

**Outbound is the chat id.** Grafana and OpenObserve write to that one chat
and nowhere else, so nobody but the operator ever receives an alert. This is
the half the repo controls: one line of Grafana's contact point, and the
`telegram_alert_chat_id` variable in each root.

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
alert bot delivers nothing until the operator presses Start on it. At Grafana's
default `info` level the log reads `failed to send telegram message: webhook
response status 403 Forbidden`. Telegram's own explanation, `bot can't initiate
conversation with a user`, rides in the response body and reaches the log only
at `debug`. Alerts fire normally in the UI and nothing arrives. This is the
step the next bot swap will trip over.

## Sending traces

Send traces to Alloy. It runs an OTLP receiver on every node, bound to
loopback, and forwards what it gets to Tempo at `192.168.2.47:4317` and to
OpenObserve at `192.168.2.29:5080`:

```
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4319   # gRPC
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4320   # HTTP
```

A workload that exports to Alloy never learns where Tempo or OpenObserve
is, so moving either does not mean redeploying it. Alloy forwards traces
only. Logs still go to stdout, where Alloy picks them up. embark and
OpenViking export this way. Nothing off the node can reach the loopback
receiver, so it needs no firewall rule. Tempo's own OTLP ports still accept
spans until Tempo is removed, but a producer that uses them skips
OpenObserve.

Traces and logs cross-link in both directions once an app emits a `trace_id`
on its log lines:

- From a log line to the trace: Grafana's Loki datasource reads `trace_id`
  from a JSON log body or from structured metadata and renders it as a link
  to that trace in OpenObserve's UI. Loki attaches that metadata itself for
  logs ingested over OTLP. In OpenObserve's `nomad` stream, a JSON line's
  top-level `trace_id` is its own column, and the log detail's "View Trace"
  button opens that trace.
- From a span to the logs: the Tempo datasource's trace-to-logs link queries
  Loki for the same trace ID, over the span's time range widened by five
  minutes either side.

Retention is 30 days, matching Loki, so a trace and the logs that reference it
expire together. Completed blocks are in the `tempo` SeaweedFS bucket. The
`tempo_data` host volume holds only the write-ahead log and blocks not yet
flushed. Traces and logs written before 2026-10-20 were not moved out of
MinIO and were deleted with it that day, so Grafana cannot show them.

Tempo's own gRPC server runs on 9096 rather than its default 9095, which Loki
already holds on that node.

For a Python service, see
[How to send Python traces to Tempo](../how-to/send-python-traces-to-tempo.md).

## Logs in OpenObserve

Alloy sends every log line it ships to Loki to OpenObserve as well, into
two log streams. Each Loki label is a column, and the line is in `body`.

| Stream | Source | Columns to filter on |
|---|---|---|
| `nomad` | Nomad task stdout and stderr | `host`, `task`, `nomad_job`, `alloc_id`, `stream` |
| `journal` | journald on each node | `host`, `unit`, `nodename`, `level` |

Loki keeps receiving every line until it is removed. Retention is 30 days in
both.

`nomad_job` is the Nomad job that ran the task, so it tells apart tasks that
share a name, such as the three `oauth2-proxy` tasks. Loki has the same
label, and `job` stays `nomad` there. The `nomad-allocs` task in the Alloy job
lists its node's allocations every 10 seconds, so a new allocation's lines
carry `nomad_job` within about 25 seconds. Lines read before that, or in the
first moments after Alloy restarts, ship without it.

The "Logs" dashboard in the `lab` folder charts log volume overall, by task
and by host, errors per task, and the 20 noisiest journald units and Nomad
tasks. Grafana's "Live tail" and "Error tail" are not on it: use
OpenObserve's Logs page to tail and search. In every OpenObserve dashboard, a
logs panel shows the newest 100 lines, and a rate counts lines per minute or
per five minutes, where Grafana showed lines per second. Dashboards with log
panels open on the last hour.

## Trace dashboards and the trace alert

Trace dashboards are in OpenObserve, in the folder `lab`. "OpenViking traces"
shows the keyword and diversity pass outcomes, pgvector p95 by operation, and
the average keyword hits and rows per search. Grafana's OpenViking dashboard
keeps the same five panels on Tempo until Tempo is removed.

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
the `openobserve` job. `TempoTracesDropped` still watches Tempo.

## LLM agents and sessions

OpenObserve's LLM section lists each Bifrost virtual key as an agent, by the
key's name (hermes, openviking and the rest). The name comes from the agent
mapping in `deployments/applications/openobserve/gen_ai/agent_mapping.json`,
which every apply of the applications root pushes with
`scripts/openobserve_push_genai_settings.sh`. A mapping edited in the UI goes
back to the file on the next apply. Calls made before the first push have no
agent, and a new agent shows up tens of seconds after its first call.

Each Bifrost call counts once, as its `chat <model>` span: Alloy strips the
LLM fields from Bifrost's root span on the way to OpenObserve. A call Bifrost
refuses (a blocked model or an unknown key) counts as its root span and has
no agent.

Its Sessions view groups Hermes chats and Claude Code launches, and the agent
filter finds them with their tokens. Hermes sends its session id with every
call. Claude Code shows with its tokens only when you start it through the
wrapper, see
[How to group Claude Code sessions in OpenObserve](../how-to/group-claude-code-sessions-in-openobserve.md).
Without the wrapper a Claude Code session still shows, with 0 tokens.
Hermes's title calls and OpenViking's calls belong to no session.

Models with no per-token cost, the Ollama Cloud models and embark's
`embedding` and `reranker`, are priced at $0 by
`deployments/applications/openobserve/gen_ai/model_pricing.json`, which the
same script pushes on every apply. A model missing from that file shows as
unpriced: when Bifrost starts serving a new Ollama Cloud model, add an entry
for it, with its `match_pattern` built as the others are, and apply. Gemini
and Typesafe keep OpenObserve's built-in prices. Spans stored before a push
keep their old status.

## Metrics dashboards in OpenObserve

"Cluster Overview", "Nomad", "SeaweedFS", "Bifrost", "Embark", "Ingress",
"NATS", "Node Detail", "OpenViking", "PostgreSQL", "Retrieval Quality" and
"Application Services" are also in OpenObserve's `lab` folder, rebuilt from
their Grafana twins. Grafana keeps its copies. The service dashboards keep
the panels that show whether a service is up, its traffic, its errors, its
latency and how full it is. Each dashboard's description names the Grafana
panels it leaves out and why. Each Grafana log panel has a twin of the same
title, read from the log streams. The OpenObserve copies have no filters: they
chart every job, node, proxy, stream and database.

Bifrost's "Provider key health" skips the keys in `bifrost_unmonitored_keys`,
which the applications root reads from `vars/prod.tfvars`, as the
infrastructure root does. Set it in both, or the applications apply fails.

Prometheus remote-writes to OpenObserve only the metric names these dashboards
and the OpenObserve alerts query, within 3,000 live series. The keep rule in
`deployments/infrastructure/services/prometheus.hcl` lists them. Embark's HTTP
metrics come only from Embark, PostgreSQL's only from the `postgres` job, and
the Bifrost and SeaweedFS latency histograms keep seven of their bounds, so a
p95 there is coarser than in Grafana. Any other metric is in Prometheus only,
so query it through Grafana. OpenObserve stores metric names in lowercase, so a
PromQL query there writes `node_memory_memtotal_bytes`, not
`node_memory_MemTotal_bytes`. To chart a new metric, add its name to the keep
rule in Prometheus's spelling and its panel to the dashboard file, then apply
both roots. Data starts at that apply.

Grafana's Nomad dashboard has no "Raft leader last contact", "Failed allocs
(last)" or "Memory cache per task" panels, because Nomad emits none of those
metrics. "Allocations by status" counts every node, not the jobs the Job
filter picks. "Restarts" and "OOM kills" stay empty until a task restarts or
is OOM-killed.

## Infra > Hosts in OpenObserve

OpenObserve's Infra > Hosts page lists every node by its Nomad name with CPU,
memory, disk, load and network. The `otel-hostmetrics` system job sends six
metrics for it: `system_cpu_time`, `system_cpu_load_average_15m`,
`system_memory_usage`, `system_memory_utilization`, `system_filesystem_usage`
and `system_network_io`, and nothing else.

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
is Grafana's, Prometheus's and Loki's job.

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
