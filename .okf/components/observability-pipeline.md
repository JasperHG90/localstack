---
type: component
title: The observability pipeline
description: "How metrics, logs, traces and alerts move through the cluster today: which Terraform root owns each of Prometheus, OpenObserve, Alloy, node-exporter and the host metrics collector, why they split across both roots, and the traps that shaped Alloy's ports, the collector's memory, the keyless SeaweedFS access and the alert rules."
tags: [monitoring, prometheus, openobserve, alloy, alerting, observability]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: prometheus-jobspec
    resource: deployments/infrastructure/services/prometheus.hcl
  - id: prometheus-jobspec-config
    resource: deployments/infrastructure/services/prometheus/prometheus.yml
  - id: openobserve-alerts
    resource: deployments/applications/openobserve/alerts
  - id: alloy-jobspec
    resource: deployments/infrastructure/services/alloy.hcl
  - id: alloy-nomad-alloc-targets
    resource: deployments/infrastructure/services/alloy/nomad_alloc_targets.py
  - id: macbook-jobspec
    resource: deployments/infrastructure/services/macbook-observability.hcl
  - id: openobserve-jobspec
    resource: deployments/applications/services/openobserve.hcl
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-storage
    resource: deployments/applications/storage.tf
  - id: infra-secrets
    resource: deployments/infrastructure/secrets.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: alloy-test
    resource: cli/tests/test_alloy.py
  - id: otel-hostmetrics-jobspec
    resource: deployments/infrastructure/services/otel-hostmetrics.hcl
  - id: otel-hostmetrics-jobspec-config
    resource: deployments/infrastructure/services/otel-hostmetrics/config.yaml
  - id: otel-hostmetrics-test
    resource: cli/tests/test_otel_hostmetrics.py
  - id: otel-postgres-jobspec
    resource: deployments/applications/services/otel-postgres.hcl
  - id: otel-postgres-config
    resource: deployments/applications/services/otel-postgres/config.yaml
  - id: openviking-config-check
    resource: scripts/check_openviking_config.py
---

# The observability pipeline

Six Nomad jobs collect and show what the cluster does. Four of them are in
the infrastructure root and two in the applications root. Grafana was
removed on 2026-12-11
([ADR 0052](/decisions/0052-remove-grafana-without-a-soak-openobserve-is-the-only-dashboard-and-alert-ui.md)),
which left OpenObserve the only dashboard and alert UI. The trace store beside
it went the same day
([ADR 0054](/decisions/0054-remove-tempo-without-a-soak-openobserve-is-the-only-trace-store.md)),
which left OpenObserve the only trace store. Loki was removed the same day
([ADR 0058](/decisions/0058-remove-loki-openobserve-is-the-only-log-store.md)),
which left it the only log store. Apart from the host
volumes, no Terraform reference connects the two halves: every other link
between them is a literal node address, or the literal KV path of an
OpenObserve token.
What each service exposes to a user is in `docs/reference/monitoring.md`. The
original build plan, kept as history, is
[Monitoring stack original build plan](/components/monitoring-stack.md).

## The pieces

| Job | Root | Placement | Ports | Durable state |
|---|---|---|---|---|
| `node-exporter` | infrastructure | system job, every node | 9100 | none |
| `alloy` | infrastructure | system job, every node | 12345, OTLP 4319/4320 on loopback | read positions on `alloy_data`, one host volume per node |
| `otel-hostmetrics` | infrastructure | system job, every node | none | none |
| `macbook-observability` | infrastructure | `hermes-macbook`, where the three system jobs above do not run and this one does their work natively | 9100, 12345 and OTLP 4319/4320 on loopback | read positions in `/opt/nomad/alloy-data` |
| `otel-postgres` | applications | `ubuntu` (192.168.2.47) | none | none |
| `prometheus` | infrastructure | `ubuntu` (192.168.2.47) | 9090 | `prometheus_data` host volume, 30d TSDB |
| `openobserve` | applications | `orangepi4a` (192.168.2.29) | 5080 UI and OTLP/HTTP, the UI through the edge with sign-in through Dex | `openobserve` SeaweedFS bucket, metadata on `openobserve_data` |

The jobspecs are under `deployments/infrastructure/services/` and
`deployments/applications/services/`. All three of their host volumes are
`nomad_dynamic_host_volume` resources in
`deployments/infrastructure/services.tf`, including the one OpenObserve
mounts.

## Why the stack spans two roots

OpenObserve is in the applications root because its bucket is there
(`deployments/applications/storage.tf`). Its host volume, and the SeaweedFS
role it logs in through (`local.seaweedfs_iam`), are in the infrastructure
root. So the apply order is
infrastructure first, then applications. Applying applications first registers
a job whose volume does not exist yet, and the alloc waits.

The rest crosses the roots by literal address. Alloy exports logs and
traces to OpenObserve at `192.168.2.29:5080`. Alloy's OpenObserve token is the
one Vault handoff: the infrastructure root writes KV
`default/alloy/openobserve` with a placeholder, and the applications root
patches the real token in. It patches the same token into
`default/otel-hostmetrics/openobserve` for the host metrics collector, which
may read only its own KV prefix, and into `default/otel-postgres/openobserve`
for the Postgres collector, whose placeholder the applications root writes
because that job runs there.
Moving OpenObserve off `orangepi4a` means editing by hand, with no plan
pointing at any of them: `alloy.hcl`, the two collectors' `config.yaml`,
Prometheus's remote write, the firewall rules, and the host volume's node
constraint. No workload names a trace store: every one sends to Alloy on
loopback.

## How each signal travels

**Metrics.** Prometheus scrapes these targets
(`deployments/infrastructure/services/prometheus/prometheus.yml`):

- Static targets for Nomad (all six agents), Consul, HAProxy, the Postgres
  exporter, SeaweedFS, OpenObserve and node-exporter. OpenObserve's
  `/metrics` sits outside its auth, beside `/healthz`. The `node` and `nomad` jobs
  relabel `instance` to the hostname. The `node` job also has the RISC-V board,
  which is not a cluster node and runs Ubuntu's node_exporter.
- `cluster_maintainer`, the three agents with a port on that board, by address.
  Their `/metrics` asks for no token, and the board lets in only the nodes of
  Prometheus and agentgateway. See [orange-pi-rv2](/nodes/orange-pi-rv2.md).
- `omlx`, an exporter on `192.168.2.14:9101` beside the operator's LAN LLM
  server, which is not a cluster node. Its `up` says the exporter answers.
  `omlx_up` and `omlx_ready` say oMLX itself answers and has models loaded.
- Dedicated jobs for agentgateway and OpenViking. agentgateway's metrics port has
  no login, so its firewall rule admits Prometheus alone.
- `consul_services`, which keeps any Consul service tagged `prometheus` and
  honors a `metrics_path` service meta key. embark arrives this
  way.

Host metrics for OpenObserve's Infra > Hosts page take another route. That
page reads OpenTelemetry hostmetrics names (`system_*`) with `host.name` and
`os.type`, and Alloy v1.19.2 has no hostmetrics receiver
(spike:openobserve-infra-views/1). So `otel-hostmetrics`
(`deployments/infrastructure/services/otel-hostmetrics.hcl`, config in
`otel-hostmetrics/config.yaml` beside it) runs the
OpenTelemetry Collector contrib image on every node with only that receiver,
reading the host through `/` bound read-only at `/hostfs` and host networking.
It enables six metrics, the ones the page reads, so OpenObserve holds six
streams for it, and sets `host.name` to the Nomad node name. It sends them
over OTLP/HTTP to `192.168.2.29:5080` with Alloy's ingest-only token. Why a
second agent instead of Alloy is the draft decision record
[Host metrics come from an OpenTelemetry Collector
job](/decisions/0049-host-metrics-come-from-an-opentelemetry-collector-job.md).

Postgres metrics for the Databases page take a third route: `otel-postgres`
runs the same image with only the postgresql receiver, as one allocation, and
its config is a YAML file in git. See
[OpenObserve](/components/openobserve.md#the-databases-page).

**Logs.** Alloy replaced Promtail (end of life 2 March 2026) in `9a84f24`. It
reads journald and every Nomad alloc's `*.std{out,err}.N` files, and derives
`alloc_id`, `task` and `stream` from the path with three anchored relabel
rules, because Alloy has no filename source for a regex stage. It keeps its
read positions on `alloy_data`, a host volume on each of the five nodes
mounted at `/var/lib/alloy`, so a restart or a re-registration resumes
rather than re-ships. Before, the positions sat in the alloc dir, and every
re-registration replaced the allocation, started with none and re-shipped all
alloc logs and 12 hours of journald. On 2026-12-09 that replay OOM-killed
Loki, which ran then, three times. A SIGKILL or OOM kill still replays the
seconds read since the last timed save. Alloy is a system job and skips a node
with no `alloy_data` without an error, so `cli/tests/test_alloy.py` pins the five hostnames.
A node can also lose Alloy with its volume in place. On 2027-01-02 `ubuntu` had
none, about 19 hours after it reconnected to Nomad, while its other system jobs
ran. Both backup alerts read logs from that node, so without them they fire
whether or not the backup ran. `nomad job eval alloy` placed it at once. Nomad had already deleted the
records that would show why, so the cause is unknown. The alert `AlloyDown` now
names such a node after 10 minutes.

Each source sends every line to OpenObserve on `orangepi4a`, through an
`otelcol.receiver.loki`, a batch processor and an OTLP/HTTP exporter of its
own. The `loki.source`, `loki.enrich` and `loki.process` component names are
Alloy's log pipeline. The Loki service was removed on 2026-12-11. Alloc-file
lines go to OpenObserve's `nomad` stream and journald lines to `journal`, with
Alloy's labels as columns (spike:openobserve-logs/1).
Streams are per source, never per job or node, because each stream costs
OpenObserve memory and a column costs none. The exporters reuse the trace
leg's ingest-only token. Each exporter retries for 15 minutes and queues
1,000 batches of at most 2,000 lines, enough for a 10-minute outage at the
cluster's about 53 lines/s with no line lost (spike:openobserve-logs/6). A
longer outage, or a 401, loses lines: no second store keeps a copy.
Loki had one until it was removed on 2026-12-11, and its 30 days of logs were
deleted with it.

Alloc-file lines also carry `nomad_job`, the Nomad job name,
because two jobs run a task called `oauth2-proxy`. The label is added after
`loki.source.file "nomad_alloc"`, by a `loki.enrich` that matches each line's
`alloc_id`, never on the file targets. Alloy v1.19.2 keys read positions by
path plus target labels, so a new target label replays the file from the top
(spike:nomad-log-job-label/1). `loki.enrich` is experimental in v1.19.2, so
Alloy runs with `--stability.level=experimental`. It passes on lines it cannot
match without the label.

The matches come from `nomad-allocs`, a poststart sidecar in the Alloy job
(`deployments/infrastructure/services/alloy/nomad_alloc_targets.py`). Every 10
seconds it lists its node's allocations from the Nomad Task API socket with its
workload identity, and writes them as a file-SD target file in the shared alloc
dir, which `discovery.file` reads (spike:nomad-log-job-label/9 and /11).
`nomad_acl_policy.alloy_nomad_allocs` gives that one task `read-job` and nothing
else. The draft decision record [Jobs read Nomad state through the Task API with
their own workload
identity](/decisions/0053-jobs-read-nomad-state-through-the-task-api-with-their-own-workload-identity.md)
makes this the rule for any job that reads Nomad state. Reading container labels
through the podman socket was tried first and dropped: podman 3.4.4 on
jetson-orin-nano and orangepi4a reports no network for host-network containers,
so `discovery.docker` finds none of them (spike:nomad-log-job-label/8). The
sidecar's 20 MB and 20 MHz come out of Alloy's share
(spike:nomad-log-job-label/14). Alloy runs with `GOMEMLIMIT=163MiB` under its
192 MB, raised from 108 MB on 2026-12-12 so a first start can replay an hour
of persistent journal (spike:alloy-persistent-journal/2). Alloy is a system
job, so a raise must fit the node with the least free memory, or Alloy stops
on that node. A sidecar that crashes restarts
with a delay and leaves Alloy running, but one whose image fails to pull fails
the whole allocation (spike:nomad-log-job-label/16).

On the way to the `nomad` stream, `loki.process "nomad_trace_id"` lifts
a line's trace id and span id into labels, which become the columns `trace_id`
and `span_id`. It finds them with a regex as `"trace_id":"..."`, `trace_id=...`
or agentgateway's `trace.id=...`. Podman puts a time, the stream and an `F` before
each line, so the `stage.json` used until 2026-12-21 matched no real line and the
column never existed. A line without an id passes unchanged.
OpenObserve's log detail shows "View Trace" for that column only with
`O2_SERVICE_STREAMS_ENABLED = "false"` in its job, which drops the
"Correlated" tabs (spike:openobserve-log-trace-links/2). It also breaks "View
Logs" on a span: v1.2.0 asks that service which streams to search, so the button
always says "No correlated logs found for this span". Turned on in a local copy,
the service still learned no stream, so it stays off. "View Trace" starts on the
first trace stream by name, which is `_evaluator`, and says "Trace not found" there.
No setting changes that, so `ZO_ENABLE_CROSS_LINKING` is on and
`deployments/applications/openobserve/cross_links.json` adds "Open trace" to the
`trace_id` field, which always opens `default`. Journald lines are
not parsed: no unit writes trace ids there.

`loki.source.journal "journal"` sets no `path`, so Alloy reads both the
volatile `/run/log/journal` and the persistent `/var/log/journal`. firebat,
radxa-dragon-q6a and ubuntu keep only the persistent one, and until
2026-12-12 their journald never reached OpenObserve. With OpenObserve down at
a first start, the journal leg alone held 156 MiB on radxa-dragon-q6a, since
the queue keeps the whole replayed hour (spike:alloy-persistent-journal/1).

Journald's `max_age` is `1h`: with a lost cursor Alloy re-reads one hour,
where it used to re-read 12. OpenObserve refuses records older than 5 hours
inside an HTTP 200, so Alloy would count an old replay delivered and lose it
without a log line (spike:openobserve-logs/3). So if Alloy is down for over
an hour while its node stays up, older journald lines are lost. Positions are
keyed by component name, and renaming `loki.source.file "nomad_alloc"` or
`loki.source.journal "journal"` re-ships everything. `cli/tests/test_alloy.py`
pins both labels.

**Traces.** A workload that follows the cluster convention sends OTLP to
`127.0.0.1:4319` on its own node, and Alloy batches it and forwards each batch
to OpenObserve over OTLP/HTTP, the cluster's only trace store.
embark and OpenViking do this, and `scripts/check_openviking_config.py`
refuses any other trace endpoint in OpenViking's `ov.conf.json`. Alloy's
receiver binds
loopback on purpose: producers never learn where the store is, and no
firewall rule is needed.

If OpenObserve answers 401 or is down, Alloy retries the trace batches with
its default settings and then drops them. No second store keeps a copy.
Alloy authenticates to OpenObserve with an ingest-only token from Vault, never
a user login. That makes Alloy, and so log shipping, wait for an unsealed
Vault whenever an allocation starts. How OpenObserve, its
token and its dashboards are built is
[OpenObserve](/components/openobserve.md).

## Traps that shaped the current config

- **Alloy's OTLP ports are 4319/4320, not the defaults.** Alloy is a system
  job, so claiming a port another job already binds on some node fails
  placement on that node, and that node's logs stop shipping without an error.
  The same reasoning bounds Alloy's reservation, 192 MB for Alloy and 20 MB
  for its sidecar: it has to fit the node with the least free memory.
- **The host metrics collector's 128 MB is a hard limit.** The job
  sets no `memory_max`, so `memory` is the cgroup cap. Uncapped, the collector reached 198 MiB in its
  first 90 seconds because Go's GC put off collecting
  (spike:openobserve-infra-views/6). With `GOMEMLIMIT=100MiB` and a
  `memory_limiter` first in the pipeline it peaked at 55 MiB under a 128 MiB
  cap (spike:openobserve-infra-views/9). Those 128 MB add to Alloy's 212 on
  every node (192 for Alloy, 20 for its sidecar). On 2026-12-09 ubuntu had
  the least unallocated memory, 136 MB
  (spike:openobserve-infra-views/10), so it keeps 8 MB after this job.
  Rechecked right before the apply that evening: firebat 9243, jetson-orin-nano
  1283, orangepi4a 680, radxa-dragon-q6a 534, ubuntu 136 MB. After the apply
  all five allocations ran, each with one restart when Nomad rendered the
  real token. Infra > Hosts listed five linux hosts, each host's used memory
  within 0.3 points of node_exporter's MemAvailable figure and its `/` size
  within 0.01% of `node_filesystem_size_bytes`, from exactly six `system_*`
  streams.
- **Keyless SeaweedFS access.** OpenObserve mounts a Workload Identity JWT
  with audience `seaweedfs` and trades it at SeaweedFS's STS for a role named
  after the job. The role is in `local.seaweedfs_iam` in
  `deployments/infrastructure/services.tf` and trusts only its own job's
  `nomad_job_id` and `sub` ([ADR 0017](/decisions/0017-seaweedfs-keyless-roles-bound-per-job.md)).
  OpenObserve's client reads the standard web-identity variables (see
  [OpenObserve](/components/openobserve.md#keyless-storage)). A client built
  on aws-sdk-go v1 cannot do that and needs a `credential_process` helper
  instead, as the registry has:
  `docs/how-to/give-an-aws-sdk-go-service-keyless-seaweedfs-access.md`.

## Alerts

Alerts go to one Telegram chat through OrangeClusterAlertBot, a send-only bot
separate from Hermes's (G3). OpenObserve is the alert engine. Its alerts are
JSON files in `deployments/applications/openobserve/alerts/` that the
applications root pushes on every apply, each message starting
`[OpenObserve]`. See [OpenObserve](/components/openobserve.md#alerts). The
bot token is hand-written at `default/alerting/telegram`, a path no job owns,
and the applications root's `var.telegram_alert_chat_id` holds the chat. No
Terraform resource writes the token, so swapping bots is a Vault edit and an
applications apply. `openobserve-watcher` messages the same chat when
OpenObserve itself is down. The user-facing side is under "Where alerts go" in
`docs/reference/monitoring.md`.

`cluster-health.json` evaluates every minute. `retrieval-quality.json`
evaluates every five minutes. Three alerts couple
the files to other jobs:

- `ScrapeJobMissing` asserts that eleven named scrape jobs exist, `seaweedfs`
  and `openobserve` among them. For static
  targets such as `agentgateway` and `openviking`, the series exists as soon as
  Prometheus has the job.
- `OpenVikingDown` carries a 50m `for`, sized off OpenViking's measured 44m46s
  worst boot. `OpenVikingNotReady` carries 10m and sees no data during a boot.
  See [the OpenViking service](/components/openviking-service.md). Both rules
  came with `a055dcf`. A known gap: this Nomad build exports no restart series, so a restart
  loop with fast boots raises no alert.
- `OpenObserveTraceIngestFailing` fires when OpenViking served retrievals in
  the last 30 minutes but OpenObserve's `zo_ingest_records{stream_type="traces"}`
  did not grow, or when `zo_ingest_errors` grew. OpenViking's request counter
  stands in for "spans should be arriving", so quiet hours stay quiet.

## Firewall

Prometheus answers without authentication, so its ufw rule names callers
(N1). The Prometheus and node-exporter rules are in `local.firewall_rules` in
`deployments/infrastructure/services.tf`. OpenObserve's 5080 rule, in the same
local in `deployments/applications/services.tf`, admits all six node
addresses, because every node ships. OpenObserve authenticates, but Alloy
still needs the port open from each node. On the MacBook, pf lets only
Prometheus's node reach 9100. Loki's push rule on 3100 had
five addresses and was removed with Loki on 2026-12-11.
Grafana's LAN and tailnet rule on 3000 went with Grafana on 2026-12-11.

Every rule is one-way: `null_resource.firewall` runs `ufw allow` on create and
nothing on destroy. N1 also found that any ufw write rebuilds the live chain
from `/etc/ufw/user.rules`, and a dry run showed the narrowing apply would have
dropped a hand-added Grafana rule. N1 saved it in the same apply. That is
[ufw rules outside user.rules](/practices/ufw-rules-outside-user-rules.md).
Why none of these services is behind the edge is
`docs/explanation/why-monitoring-is-not-behind-the-edge.md`.

## Invariants and what enforces them

| Must stay true | Enforced by |
|---|---|
| The `openobserve` role in `local.seaweedfs_iam` trusts its job's `nomad_job_id` and `sub`, and the job asks for its own role ARN | nothing, and a mismatch fails the STS exchange at runtime |
| Every node address stays on the OpenObserve 5080 rule | `cli/tests/test_openobserve.py` |
| Alloy sends traces only to OpenObserve, and the OpenObserve token comes from Vault | `cli/tests/test_alloy.py` |
| Each log source feeds only its own OpenObserve stream, and the source labels stay put | `cli/tests/test_alloy.py` |
| The Nomad file targets and their labels stay unchanged, `nomad_job` is added after the source, and the poller's policy grants only `read-job` | `cli/tests/test_alloy.py`, `cli/tests/test_nomad_alloc_targets.py` |
| The host metrics collector enables only the six metrics the Hosts page reads, under a hard 128 MB with `GOMEMLIMIT` and `memory_limiter` | `cli/tests/test_otel_hostmetrics.py` |
| The Postgres collector enables only the five metrics and the query-sample event the Databases page reads, every 60 s, under a hard 128 MB | `cli/tests/test_openobserve_db_metrics.py` |
| Named scrape jobs exist | `ScrapeJobMissing` |

## Not built

T5 (blocked) would alert on edge certificate expiry and needs a blackbox
exporter first.

## Related

- [The host firewall](/components/host-firewall.md)
- [Host volumes](/components/host-volumes.md)
- [SeaweedFS](/components/seaweedfs.md)
- [MinIO](/components/minio.md)
- [The workload identity chain, as
  built](/components/workload-identity-chain.md)
- [The two Terraform roots](/components/terraform-roots.md)

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- loop ticket `N1-netsec-restrict-prometheus-loki-to-cluster` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `G1-grafana-native-oidc-login` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `G3-alerts-standalone-telegram-bot` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `R13-rollout-loki-registry-keyless-minio` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
