---
type: component
title: The observability pipeline
description: "How metrics, logs, traces and alerts move through the cluster today: which Terraform root owns each of Prometheus, Grafana, Loki, Tempo, OpenObserve, Alloy, node-exporter and the host metrics collector, why they split across both roots, and the traps that shaped Tempo's memory, the keyless SeaweedFS access and the alert rules."
tags: [monitoring, prometheus, grafana, loki, tempo, openobserve, alloy, alerting, observability]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: prometheus-jobspec
    resource: deployments/infrastructure/services/prometheus.hcl
  - id: grafana-jobspec
    resource: deployments/infrastructure/services/grafana.hcl
  - id: alert-rules
    resource: deployments/infrastructure/services/grafana/alert-rules.yaml
  - id: openobserve-alerts
    resource: deployments/applications/openobserve/alerts
  - id: alloy-jobspec
    resource: deployments/infrastructure/services/alloy.hcl
  - id: alloy-nomad-alloc-targets
    resource: deployments/infrastructure/services/alloy/nomad_alloc_targets.py
  - id: loki-jobspec
    resource: deployments/applications/services/loki.hcl
  - id: tempo-jobspec
    resource: deployments/applications/services/tempo.hcl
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

Eight Nomad jobs collect and show what the cluster does. Five of them are in
the infrastructure root and three in the applications root. Apart from the host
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
| `otel-postgres` | applications | `jetson-orin-nano` (192.168.2.46) | none | none |
| `prometheus` | infrastructure | `ubuntu` (192.168.2.47) | 9090 | `prometheus_data` host volume, 30d TSDB |
| `grafana` | infrastructure | `ubuntu` | 3000 | `grafana_data` host volume |
| `loki` | applications | `ubuntu` | 3100, gRPC 9095 | `loki` SeaweedFS bucket, WAL on `loki_data` |
| `tempo` | applications | `ubuntu` | 3200, gRPC 9096, OTLP 4317/4318 | `tempo` SeaweedFS bucket, WAL on `tempo_data` |
| `openobserve` | applications | `orangepi4a` (192.168.2.29) | 5080 UI and OTLP/HTTP, behind oauth2-proxy on 4183 | `openobserve` SeaweedFS bucket, metadata on `openobserve_data` |

The jobspecs are under `deployments/infrastructure/services/` and
`deployments/applications/services/`. All five host volumes are
`nomad_dynamic_host_volume` resources in
`deployments/infrastructure/services.tf`, including the three that Loki, Tempo
and OpenObserve mount.

## Why the stack spans two roots

Loki and Tempo are in the applications root because their buckets are there
(`deployments/applications/storage.tf`). Their host volumes, and the SeaweedFS
roles they log in through (`local.seaweedfs_iam`), are in the infrastructure
root. So the apply order is
infrastructure first, then applications. Applying applications first registers
a job whose volume does not exist yet, and the alloc waits.

The rest crosses the roots by literal address. Grafana's datasources dial
`192.168.2.47:9090`, `:3100` and `:3200`. Alloy pushes to
`192.168.2.47:3100/loki/api/v1/push` and exports traces to `192.168.2.47:4317`
and to OpenObserve at `192.168.2.29:5080`. Alloy's OpenObserve token is the
one Vault handoff: the infrastructure root writes KV
`default/alloy/openobserve` with a placeholder, and the applications root
patches the real token in. It patches the same token into
`default/otel-hostmetrics/openobserve` for the host metrics collector, which
may read only its own KV prefix, and into `default/otel-postgres/openobserve`
for the Postgres collector, whose placeholder the applications root writes
because that job runs there.
Moving Loki or Tempo off `ubuntu` means editing by hand, with no plan pointing
at any of them: `grafana.hcl`, `alloy.hcl`, the `tempo` target in
`prometheus.hcl`, the firewall rules, and the host volumes' node constraint.
No producer names a trace store: every one sends to Alloy on loopback.

## How each signal travels

**Metrics.** Prometheus scrapes three kinds of target
(`deployments/infrastructure/services/prometheus.hcl`):

- Static targets for Nomad (all five agents), Consul, HAProxy, the Postgres
  exporter, SeaweedFS, Tempo, OpenObserve and node-exporter. OpenObserve's
  `/metrics` sits outside its auth, beside `/healthz`. The `node` and `nomad` jobs
  relabel `instance` to the hostname.
- Dedicated jobs for Bifrost and OpenViking. Bifrost's `/metrics` needs basic
  auth since B1, and the shared discovery job cannot carry a per-target
  credential. The credential is a copy at `default/prometheus/bifrost-admin`,
  written by `vault_kv_secret_v2.prometheus_bifrost_admin` in
  `deployments/infrastructure/secrets.tf` from the externally seeded
  `default/bifrost/credentials`. Rotating the source without an infrastructure
  apply leaves Prometheus scraping with a stale password and reading 401.
- `consul_services`, which keeps any Consul service tagged `prometheus` and
  honors a `metrics_path` service meta key. embark and driftwatch arrive this
  way.

Host metrics for OpenObserve's Infra > Hosts page take another route. That
page reads OpenTelemetry hostmetrics names (`system_*`) with `host.name` and
`os.type`, and Alloy v1.19.2 has no hostmetrics receiver
(spike:openobserve-infra-views/1). So `otel-hostmetrics`
(`deployments/infrastructure/services/otel-hostmetrics.hcl`) runs the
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
alloc logs and 12 hours of journald. On 2026-12-09 that replay OOM-killed Loki
three times. A SIGKILL or OOM kill still replays the seconds read since the
last timed save. Alloy is a system job and skips a node with no `alloy_data`
without an error, so `cli/tests/test_alloy.py` pins the five hostnames.

Each source sends every line to two places: Loki on `ubuntu`, through the
one `loki.write "default"`, and OpenObserve on `orangepi4a`, through an
`otelcol.receiver.loki`, a batch processor and an OTLP/HTTP exporter of its
own. Alloc-file lines go to OpenObserve's `nomad` stream and journald lines
to `journal`, with the Loki labels as columns (spike:openobserve-logs/1).
Streams are per source, never per job or node, because each stream costs
OpenObserve memory and a column costs none. The exporters reuse the trace
leg's ingest-only token, and a 401 or a stopped OpenObserve drops or retries
only that leg. Each exporter retries for 15 minutes and queues 1,000 batches
of at most 2,000 lines, enough for a 10-minute outage at the cluster's about
53 lines/s with no line lost (spike:openobserve-logs/6). Loki keeps getting
every line until `grafana-loki-removal` retires it after a soak that compares
daily counts per source.

Alloc-file lines on both legs also carry `nomad_job`, the Nomad job name,
because three jobs run a task called `oauth2-proxy`. The label is added after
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
identity](/decisions/0052-jobs-read-nomad-state-through-the-task-api-with-their-own-workload-identity.md)
makes this the rule for any job that reads Nomad state. Reading container labels
through the podman socket was tried first and dropped: podman 3.4.4 on
jetson-orin-nano and orangepi4a reports no network for host-network containers,
so `discovery.docker` finds none of them (spike:nomad-log-job-label/8). The
sidecar's 20 MB and 20 MHz come out of Alloy's share, because orangepi4a and
ubuntu have no memory left to reserve, and Alloy runs with `GOMEMLIMIT=92MiB`
under its 108 MB (spike:nomad-log-job-label/14). A sidecar that crashes restarts
with a delay and leaves Alloy running, but one whose image fails to pull fails
the whole allocation (spike:nomad-log-job-label/16). `nomad_job` adds no Loki
streams in steady state, because `alloc_id` is already a label.

On the way to the `nomad` stream only, `loki.process "nomad_trace_id"` lifts
a JSON line's top-level `trace_id` into a label, which becomes a column
(spike:openobserve-log-trace-links/1). A line that is not JSON, or has none,
passes unchanged, and `"trace_id":""` lands as an empty string. Loki's leg
stays unparsed, because a label per trace id is too many Loki streams.
OpenObserve's log detail shows "View Trace" for that column only with
`O2_SERVICE_STREAMS_ENABLED = "false"` in its job, which drops the
"Correlated" tabs (spike:openobserve-log-trace-links/2). Journald lines are
not parsed: no unit writes trace ids there.

Journald's `max_age` is `1h`: with a lost cursor Alloy re-reads one hour,
where it used to re-read 12. OpenObserve refuses records older than 5 hours
inside an HTTP 200, so Alloy would count an old replay delivered and lose it
without a log line (spike:openobserve-logs/3). The same bound applies to
Loki's leg: if Alloy is down for over an hour while its node stays up, older
journald lines are lost on both. Positions are keyed by component name, and
renaming `loki.source.file "nomad_alloc"` or `loki.source.journal "journal"`
re-ships everything. `cli/tests/test_alloy.py` pins both labels.

**Traces.** A workload that follows the cluster convention sends OTLP to
`127.0.0.1:4319` on its own node, and Alloy batches it and forwards each batch
to two stores: Tempo over gRPC (`9767488`) and OpenObserve over OTLP/HTTP.
embark, OpenViking and Bifrost do this, and `scripts/check_openviking_config.py`
refuses any other trace endpoint in OpenViking's `ov.conf.json`. Alloy's
receiver binds
loopback on purpose: producers never learn where the stores are, and no
firewall rule is needed.

The two exporters fail apart. If OpenObserve answers 401 or is down, Alloy
drops or retries only that leg, and Tempo keeps receiving
(spike:openobserve-alloy-traces/4). Alloy authenticates to OpenObserve with
an ingest-only token from Vault, never a user login. That makes Alloy, and
so log shipping, wait for an unsealed Vault whenever an allocation starts.
Tempo keeps receiving until `tempo-removal` retires it. How OpenObserve, its
token and its dashboards are built is
[OpenObserve](/components/openobserve.md).

Grafana links logs to traces with two derived fields on the Loki datasource:
a regex over the JSON body for tailed Nomad logs, and a structured-metadata
label for OTLP-ingested logs, which nothing ships yet. Both open the trace in
OpenObserve's UI at `/web/traces/trace-details`. The body match needs a
service that writes JSON logs with a `trace_id` field. As of the jobspec
comment, embark writes JSON but no trace ids, so the link is armed rather
than live. Each variable in that URL carries four dollars: templatefile eats
one, Nomad's jobspec parser eats one, and Grafana's provisioning expands a
dollar-brace with one dollar from its own environment, to an empty string. The Tempo links before 2026-12-09
had two, so they arrived empty.

## Traps that shaped the current config

- **Alloy's OTLP ports are 4319/4320, not the defaults.** Alloy is a system
  job, so claiming a port another job already binds on some node fails
  placement on that node, and that node's logs stop shipping without an error.
  The same reasoning sets Alloy's reservation to 128 MB with `memory_max = 256`:
  the reservation has to fit the tightest node (`orangepi4a`).
- **The host metrics collector's 128 MB is a hard limit.** Memory
  oversubscription is off on this cluster, so Nomad drops `memory_max` and
  `memory` is the cgroup cap. Uncapped, the collector reached 198 MiB in its
  first 90 seconds because Go's GC put off collecting
  (spike:openobserve-infra-views/6). With `GOMEMLIMIT=100MiB` and a
  `memory_limiter` first in the pipeline it peaked at 55 MiB under a 128 MiB
  cap (spike:openobserve-infra-views/9). Those 128 MB add to Alloy's 128 on
  every node. On 2026-12-09 ubuntu had the least unallocated memory, 136 MB
  (spike:openobserve-infra-views/10), so it keeps 8 MB after this job.
  Rechecked right before the apply that evening: firebat 9243, jetson-orin-nano
  1283, orangepi4a 680, radxa-dragon-q6a 534, ubuntu 136 MB. After the apply
  all five allocations ran, each with one restart when Nomad rendered the
  real token. Infra > Hosts listed five linux hosts, each host's used memory
  within 0.3 points of node_exporter's MemAvailable figure and its `/` size
  within 0.01% of `node_filesystem_size_bytes`, from exactly six `system_*`
  streams.
- **Tempo's 768 MB is a ceiling, not headroom.** `GOMEMLIMIT = "600MiB"` is
  what stopped the OOM loop, because Go's GC knows nothing about the cgroup
  cap. On 2026-09-11 it settled at about 266 MiB replaying the WAL the
  unbounded config had died on every 18 seconds. The jobspec's order of levers
  is: lower `GOMEMLIMIT`, then `parquet_row_group_size_bytes`, and only then the
  memory figure.
- **The metrics generator runs `local-blocks` only.** It writes no series, so
  Prometheus is untouched. Its purpose is TraceQL metrics over span attributes
  such as `span.ov_retrieval.keyword_hits`. `storage.path` must be set or the
  generator disables itself with an info-level log and every query returns
  empty. `max_live_traces` is the only bound on the live-trace map, and
  exceeding it drops traces, which is what `TempoTracesDropped` watches.
  `max_live_traces_bytes` cannot take effect on this path, and the jobspec
  traces why through Tempo's source.
- **Keyless SeaweedFS access differs per client library.** Both jobs mount a
  Workload Identity JWT with audience `seaweedfs` at
  `secrets/nomad_seaweedfs.jwt` and trade it at SeaweedFS's STS on port 8333
  for a role named after the job. Each role lives in `local.seaweedfs_iam` in
  `deployments/infrastructure/services.tf` and trusts only its own job's
  `nomad_job_id` and `sub` ([ADR 0017](/decisions/0017-seaweedfs-keyless-roles-bound-per-job.md)).
  Tempo uses minio-go's web-identity provider (R9): the scheme on
  `TEST_IAM_ENDPOINT` is load-bearing, and dropping it gives silent anonymous
  S3. `AWS_ROLE_ARN = "arn:aws:iam::role/tempo"` is required for the same
  reason: without it minio-go sends no role and falls back to anonymous S3
  with no error. Loki vendors aws-sdk-go v1, which cannot target a non-AWS
  STS, so R13 gave it a `credential_process` helper, now at
  `local/s3-creds.sh`, which sends `RoleArn=arn:aws:iam::role/loki` and
  `RoleSessionName=loki`. `AWS_CONFIG_FILE` must be set and
  `AWS_WEB_IDENTITY_TOKEN_FILE` must not be. The static keys at
  `default/loki/seaweedfs` and `default/tempo/seaweedfs` stay in Vault as the
  rollback path. Neither job has a `vault {}` block.
- **Grafana's login has four settings that look optional.** Grafana 11.5.2's
  generic OAuth client does no OIDC discovery, so the three URLs are written
  out. `SCOPES` must contain `openid`. `ROLE_ATTRIBUTE_PATH` is a quoted
  literal, or every user lands as Viewer. `GF_SERVER_ROOT_URL` must match
  `local.grafana_redirect_url` in `deployments/infrastructure/oidc.tf`, and a
  mismatch fails at Vault with an opaque error (G1).

## Grafana is provisioned from the jobspec

Datasources, 13 dashboards, the contact point, the notification policy, the
message template and the alert rules are all Nomad templates. Terraform reads
each dashboard JSON and `alert-rules.yaml` with `file()` and passes it through
`templatefile`, so they are part of `nomad_job.grafana.jobspec`. Any edit to
one of those files, a comment included, re-registers Grafana. The dashboards
and rules use `<<<<` and `>>>>` as template delimiters so consul-template
leaves Grafana's own `{{ }}` alone, and the rules placeholder sits at column 0
so the YAML keeps its indentation. Dashboards load with `allowUiUpdates: false`:
an edit made in the UI does not persist.

Alerts go to one Telegram chat through OrangeClusterAlertBot, a send-only bot
separate from Hermes's (G3). Its token is hand-written at
`default/grafana/telegram`, and `var.telegram_alert_chat_id` holds the chat.
No Terraform resource writes the token, so swapping bots is a Vault edit. The
user-facing side is under "Where alerts go" in `docs/reference/monitoring.md`.

OpenObserve sends the same alerts, except Tempo's three, through the same bot
to the same chat, each message starting `[OpenObserve]`. They are JSON files
the applications root pushes on every apply; see
[OpenObserve](/components/openobserve.md#alerts). Both sets run until
`grafana-loki-removal` retires Grafana's.

`alert-rules.yaml` holds two groups. `cluster-health` evaluates every minute.
`retrieval-quality` evaluates every five minutes and mixes 14-day trend rules
with fixed thresholds. See [driftwatch](/components/driftwatch.md).
Three rules couple the file to other jobs:

- `ScrapeJobMissing` asserts that eleven named scrape jobs exist, `seaweedfs`
  and `openobserve` among them. For static
  targets such as `bifrost` and `openviking`, the series exists as soon as
  Prometheus has the job. For a Consul-discovered job such as `driftwatch`, it
  fires if the service is still unregistered 10 minutes after an
  infrastructure apply that names it.
- `OpenVikingDown` carries a 50m `for`, sized off OpenViking's measured 44m46s
  worst boot. `OpenVikingNotReady` carries 10m and sees no data during a boot.
  See [the OpenViking service](/components/openviking-service.md). Both rules
  came with `a055dcf`. The block above them records a known gap: this Nomad build exports no restart series, so a restart
  loop with fast boots raises no alert.
- `OpenObserveTraceIngestFailing` fires when OpenViking served retrievals in
  the last 30 minutes but OpenObserve's `zo_ingest_records{stream_type="traces"}`
  did not grow, or when `zo_ingest_errors` grew. OpenViking's request counter
  stands in for "spans should be arriving", so quiet hours stay quiet.
  `TempoTracesDropped` stays beside it until Tempo goes.

## Firewall

Prometheus, Loki and Tempo answer without authentication, so their ufw rules
name callers (N1). The Prometheus, Grafana and node-exporter rules are in
`local.firewall_rules` in `deployments/infrastructure/services.tf`. The Loki
and Tempo rules are in the same local in `deployments/applications/services.tf`.
Loki's push port, Tempo's OTLP ports and OpenObserve's 5080 admit all five
node addresses, because every node ships. OpenObserve authenticates, but
Alloy still needs the port open from each node.
Grafana stays LAN and tailnet wide on 3000, since it authenticates.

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
| The `loki` and `tempo` roles in `local.seaweedfs_iam` trust their job's `nomad_job_id` and `sub`, and each job asks for its own role ARN | nothing, and a mismatch fails the STS exchange at runtime |
| Grafana root URL equals the registered redirect URI | nothing, and a mismatch fails at login |
| Every node address stays on the Loki push and Tempo OTLP rules | nothing, and a missing node's data stops silently |
| Every node address stays on the OpenObserve 5080 rule | `cli/tests/test_openobserve.py` |
| Alloy's Tempo exporter is unchanged while OpenObserve joins, and the OpenObserve token comes from Vault | `cli/tests/test_alloy.py` |
| Alloy's Loki writer is unchanged while each log source also feeds its own OpenObserve stream, and the source labels stay put | `cli/tests/test_alloy.py` |
| The Nomad file targets and their labels stay unchanged, `nomad_job` is added after the source, and the poller's policy grants only `read-job` | `cli/tests/test_alloy.py`, `cli/tests/test_nomad_alloc_targets.py` |
| The host metrics collector enables only the six metrics the Hosts page reads, under a hard 128 MB with `GOMEMLIMIT` and `memory_limiter` | `cli/tests/test_otel_hostmetrics.py` |
| The Postgres collector enables only the five metrics and the query-sample event the Databases page reads, every 60 s, under a hard 128 MB | `cli/tests/test_openobserve_db_metrics.py` |
| Named scrape jobs exist | `ScrapeJobMissing` |
| The Bifrost scrape credential matches Bifrost's admin login | nothing but an infrastructure apply after each rotation |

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
- loop ticket `R9-rollout-tempo-keyless-minio` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `R13-rollout-loki-registry-keyless-minio` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
