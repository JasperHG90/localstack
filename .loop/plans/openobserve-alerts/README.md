---
type: plan
title: 'Plan: openobserve-alerts'
description: Move every Grafana alert rule except Tempo's to OpenObserve alerts kept in git and pushed on every apply, sending to the same Telegram chat.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:33:31+00:00'
slug: openobserve-alerts
epic: grafana-to-openobserve
depends_on: [openobserve-service-dashboards]
priority: null
schema_version: '2.0'
---

# openobserve-alerts

Relayed from: none

## Intent

The operator decided on 2026-12-09 to move everything off Grafana to
OpenObserve and retire Grafana and Loki. Every alert today is a Grafana rule in
`deployments/infrastructure/services/grafana/alert-rules.yaml`, provisioned by
`deployments/infrastructure/services/grafana.hcl` and routed by severity to the
contact point `telegram-default`, which sends through OrangeClusterAlertBot
with the token hand-written at `default/grafana/telegram` and the chat in
`var.telegram_alert_chat_id`. The file holds 35 rules in two groups
(`cluster-health` every minute, `retrieval-quality` every five minutes). All
read Prometheus. None reads logs, so no rule needs the streams
`openobserve-logs` creates.

1. **Alerts as files, pushed on every apply.** The rules become OpenObserve
   Enterprise v1.2.0 alerts, kept as JSON in
   `deployments/applications/openobserve/alerts/` and pushed by a new script,
   `scripts/openobserve_push_alerts.sh`, from a `terraform_data` in
   `deployments/applications/services.tf` that runs on every apply, the way
   `scripts/openobserve_push_dashboards.sh` pushes dashboards (ADR 0046). It
   reads root and the bot token from Vault and passes them only on stdin. The
   token comes from `default/grafana/telegram` at apply time and never enters
   git; `grafana-loki-removal` moves that path when Grafana goes. The chat id
   and the Bifrost key filter (`__BIFROST_UNMONITORED_KEYS__`, from the
   git-ignored tfvars) need variables in
   `deployments/applications/variables.tf`, because only the infrastructure
   root has them today. What the API allows (spike:openobserve-alerts/3):
   - The destination and template are keyed by name in the URL: a second POST
     gets 400, a same-body PUT 200. The push creates each when missing and
     PUTs it when it differs.
   - Alert names are not unique: a second POST of the same name mints a new
     id. The push finds each alert with
     `GET /api/v2/default/alerts?alert_name_substring=NAME`, keeps only exact
     name matches, POSTs only when there is none, and fails when there is more
     than one, as the dashboard push does for titles.
   - A same-body PUT resets the alert's silence window, so a firing alert
     notifies again at once. The push **MUST** compare the stored alert
     (`GET /api/v2/default/alerts/{id}` returns every field sent) with the
     file and PUT only when they differ. A real change to a firing alert costs
     one repeat message; that is accepted.
   - Creating an alert whose `stream_name` does not exist yet returns 404
     (spike:openobserve-alerts/6). Each alert's `stream_name` is the lowercased
     first metric its query reads. When that stream is missing, the push skips
     the alert, prints its name and the missing stream, and goes on; the next
     apply after the metric arrives creates it. The builder checks that all 32
     exist after the apply.
2. **Which rules move.** Every rule moves except the three Tempo rules
   (`TempoMemoryHigh`, `TempoOOMKilled`, `TempoTracesDropped`). Tempo is on
   its way out (`tempo-removal`), and moving them would add Tempo metrics to
   the keep list only to remove them again. Grafana keeps them until
   `tempo-removal` or `grafana-loki-removal` takes them away. Each moved rule
   keeps its name, severity, component, summary and description, and becomes
   a PromQL alert (`query_condition.type: promql`) with
   `promql_multi_alert: true`, which sends one message per firing series with
   that series' labels (`{instance}`, `{provider}`) filled into the template
   (spike:openobserve-alerts/6). `trigger_condition.frequency` counts minutes,
   not seconds as the OpenAPI says: 1 for `cluster-health`, 5 for
   `retrieval-quality`. Severity sets `silence`, the repeat window, as
   Grafana's policy does: 30 minutes for critical, 240 for warning, never 0,
   which re-notifies on every evaluation. Every rule's `for` becomes
   `pending_period_sec` (spike:openobserve-alerts/7), so a 26-hour canary rule
   still needs 26 hours of bad samples. `notify_on_recovery: true` sends a
   resolved message, as Grafana does (spike:openobserve-alerts/1). Rules are
   rewritten in OpenObserve's dialect: metric names in lowercase
   (`node_memory_memavailable_bytes`, `seaweedfs_volumeserver_disk_error_status`),
   filtering comparisons instead of `== bool 0`, so an empty result means
   nothing fires, and every `{__name__=~"..."}` selector spelled out as named
   metrics, so the keep-list test can read them. A label a rule's series lack
   shows as the literal `{label}`, so each template names only labels its
   rule's series carry.
   **The Telegram message.** The destination is an `http` destination that
   POSTs JSON to `https://api.telegram.org/bot<token>/sendMessage`
   (spike:openobserve-alerts/1). OpenObserve escapes `{rows}` values twice, so
   Telegram would show `\"` and `\n` as text, and passes `<` and `&` through
   raw, which Telegram's HTML mode refuses. So the template sends plain text
   with no `parse_mode` and builds the message from named labels and the
   alert's summary and description, never from `{rows}`. The SSRF guard
   refuses private-IP destinations only, so the public api.telegram.org is
   allowed; that orangepi4a reaches it is a check the builder runs before the
   apply.
3. **Grafana keeps running, so there is no gap.** Grafana's rules stay as they
   are until `grafana-loki-removal`, whose soak gate compares the two sets of
   alerts for 7 days. Both send to the same chat during the soak. Every
   OpenObserve message starts with `[OpenObserve]` so the operator can tell
   the two apart.
4. **Metrics the alerts read.** Prometheus remote-writes only the names in its
   keep list (ADR 0047). The alerts read about 20 names the dashboards do not,
   among them `pg_up`, `haproxy_process_start_time_seconds`,
   `bifrost_provider_key_up`, `nomad_client_allocs_memory_max_usage`,
   `zo_ingest_records`, `zo_ingest_errors`, the `openviking_*` readiness and
   retrieval counters and the `driftwatch_*` gauges. They join the keep list
   in `deployments/infrastructure/services/prometheus.hcl`, in Prometheus's
   case. The test in `cli/tests/test_openobserve_dashboards.py` that keeps the
   lowercased keep list equal to the names the dashboards query extends to the
   names the alert files query, so an alert cannot read a metric that never
   arrives and the list holds no name nothing reads. The builder counts the
   live series behind the added names in Prometheus before the apply and
   records it in the verdict, against ADR 0047's figure of 1,365 series. The
   14-day trend rules see only data from the apply onward, so for their first
   14 days they compare against a shorter average.
5. **Absence with remote_write.** `up{job="x"} == 0` still works, because
   Prometheus writes `up = 0` for a failed scrape and remote-writes it. What
   breaks is anything Prometheus must be alive to say. `PrometheusDown` reads
   `up{job="prometheus"}`, which a dead Prometheus cannot send, so in
   OpenObserve it becomes an absence rule: no `up{job="prometheus"}` sample in
   the last 5 minutes. That also fires when remote_write stops delivering.
   `ScrapeJobMissing` and `HAProxyDown` use `absent()`. In OpenObserve,
   `absent()` and `absent_over_time()` return 1 for a missing series or a
   missing stream and fire as alerts, and a present series returns empty
   (spike:openobserve-alerts/6). Each absence rule looks back far enough to
   ride out remote_write's batching delay, and
   `ScrapeJobMissing` stays quiet while `up{job="prometheus"}` is itself
   absent, so one Prometheus outage sends one alert, not one per scrape job.
6. **Who watches the watcher is out of scope.** When OpenObserve is down,
   every alert in it stops. Until `grafana-loki-removal`, Grafana's
   `ScrapeJobMissing` and `OpenObserveTraceIngestFailing` cover that. A check
   outside OpenObserve that covers it after Grafana goes ships on its own, as
   a separate ticket that `grafana-loki-removal` should wait for.
7. **Decision and docs.** ADR 0047 says the keep list **MUST** equal the names
   the dashboards query. That changes to dashboards and alerts, so a draft
   decision record supersedes that rule and records alerts as files in git
   pushed on every apply. `.okf/components/openobserve.md`,
   `.okf/components/observability-pipeline.md` and "Where alerts go" in
   `docs/reference/monitoring.md` say where alerts now come from.

The outcome that shows it worked: after an applications apply, the 32 alerts
are in OpenObserve, a second apply changes none of them, and stopping
node-exporter on one node for 6 minutes brings a `[OpenObserve]` NodeDown
message to the Telegram chat beside Grafana's.

## Problems

- P1: Every alert rule runs only in Grafana, which `grafana-loki-removal` will remove, so the cluster's alerts would stop with it
- P2: `PrometheusDown`, `ScrapeJobMissing` and `HAProxyDown` assume the evaluator scrapes; fed by remote_write, a dead Prometheus sends nothing, so as written they cannot fire or fire as a flood

## Goals

- G1: Every non-Tempo cluster alert reaches the Telegram chat from OpenObserve, defined in git, with Grafana's rules still running until the soak ends

## Outcomes

### O1: Prometheus remote-writes every metric the alerts read, and the keep-list test covers alert files
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/prometheus.hcl`, `cli/tests/test_openobserve_dashboards.py`, `cli/tests/fixtures/promql.py`
- checked by: the keep-list test comparing the lowercased keep list with the lowercased metric names of every dashboard and alert query, failing on a name in one set only; after the infrastructure apply, each added name queryable in OpenObserve's PromQL as root
- seen by: calling code

### O2: The apply pushes a Telegram destination and message template to OpenObserve with the bot token from Vault
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `new:scripts/openobserve_push_alerts.sh`, `new:deployments/applications/openobserve/alerts/telegram.json`, `deployments/applications/services.tf`, `deployments/applications/variables.tf`, `new:cli/tests/test_openobserve_alerts.py`
- checked by: tests against a fake OpenObserve API that the script creates the destination and template by name when missing, leaves them alone when they match, updates them when they differ, keeps the token and root password off command lines and output, that the destination POSTs JSON to the Telegram Bot API and the template sets no `parse_mode` and reads no `{rows}`, and that the `terraform_data` runs on every apply after `nomad_job.openobserve`; after apply, a test alert arriving in the chat with the `[OpenObserve]` prefix
- seen by: operator

### O3: Every non-Tempo Grafana rule exists as an OpenObserve alert pushed from git
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1, O2
- touches: `new:deployments/applications/openobserve/alerts/cluster-health.json`, `new:deployments/applications/openobserve/alerts/retrieval-quality.json`, `scripts/openobserve_push_alerts.sh`, `cli/tests/test_openobserve_alerts.py`
- checked by: tests that every rule in `alert-rules.yaml` except the three Tempo rules has one alert with the same name, severity, component, `pending_period_sec` equal to its `for`, `silence` of 30 or 240 minutes by severity, `frequency` in minutes, `promql_multi_alert` and `notify_on_recovery` set, PromQL with lowercase metric names, no `bool` comparison and no `__name__` regex, and that the push finds alerts by exact name in the substring search, fails on two matches, never PUTs an unchanged alert, skips an alert whose stream is missing and names it, and twice in a row leaves one copy of each; after apply, 32 alerts listed in OpenObserve, a second apply updating none, and a NodeDown message reaching the chat
- seen by: operator

### O4: Prometheus-health and absence alerts fire on missing data in OpenObserve
- kind: support
- goal: G1
- fixes: P2
- needs: O3
- touches: `deployments/applications/openobserve/alerts/cluster-health.json`, `cli/tests/test_openobserve_alerts.py`
- checked by: tests that `PrometheusDown` is an absence rule over `up{job="prometheus"}`, that `ScrapeJobMissing` is gated on `up{job="prometheus"}` being present, and that every absence rule's lookback is at least 5 minutes; after apply, stopping Prometheus for its pending duration sending one `PrometheusDown` and no `ScrapeJobMissing`
- seen by: operator

### O5: A draft decision record and the docs say where alerts come from
- kind: support
- goal: G1
- fixes: P1
- needs: O3
- touches: `.okf/decisions/`, `.okf/components/openobserve.md`, `.okf/components/observability-pipeline.md`, `docs/reference/monitoring.md`
- checked by: `kmctl check` passing with a draft record that supersedes ADR 0047's keep-list rule and records alerts in git
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve Enterprise v1.2.0 cannot deliver an alert to Telegram's Bot API. Its HTTP destination may not POST a JSON body to `https://api.telegram.org/bot<token>/sendMessage`, its template may produce invalid JSON when a row value holds a quote or a newline, or orangepi4a may not reach api.telegram.org. Then alerts need a relay job between OpenObserve and Telegram, a different design. Whether it sends a resolved message, as Grafana does, is settled with it. Settled by spike:openobserve-alerts/1: an `http` destination with a JSON template POSTed 3 valid sendMessage bodies with chat_id, parse_mode and both labels, and `notify_on_recovery: true` sent a resolved message. Absorbed: `{rows}` values are escaped twice and `<` and `&` pass raw, so the template sends plain text with no `parse_mode` and no `{rows}`. The SSRF guard refuses only private-IP hosts; that orangepi4a reaches api.telegram.org is a build-time check.
- R2: OpenObserve v1.2.0 cannot alert on PromQL over remote-written metrics the way these rules need: PromQL alerts may be missing or limited, a firing alert may not carry each series' labels (`instance`, `provider`) into the message, or `absent()` and `absent_over_time()` on a missing series may error instead of returning 1. Then the rules cannot move as PromQL and need rewriting as SQL over the metric streams, or some cannot move at all. Settled by spike:openobserve-alerts/6 (9/9 checks, Prometheus v3.2.1 remote_write into Enterprise v1.2.0): a PromQL alert with `promql_multi_alert: true` sent one message per firing series with its own `{instance}` and `{provider}`, and `absent()` and `absent_over_time()` returned 1 for a missing series or stream and fired. Absorbed: `frequency` counts minutes, `silence: 0` re-notifies every evaluation, and alert create 404s when `stream_name` does not exist yet, so the push skips such an alert and names it.
- R3: OpenObserve v1.2.0 alerts may have no pending duration like Grafana's `for` (5 minutes to 26 hours), and its PromQL may not run the subquery (`min_over_time((expr)[26h:5m])`) that would stand in for one. Then the 26-hour retrieval-quality rules would fire on a single bad sample, and those rules need another design. Settled by spike:openobserve-alerts/7 (9/9 checks): `pending_period_sec: 180` held the first message to +194 s with status `pending` until then, and `[10m:1m]` and `[26h:5m]` subqueries matched Prometheus series for series. The plan uses `pending_period_sec`; a pending period of hours was not tested, and the builder watches the first 26-hour rule that fires.
- R4: The alert, destination and template APIs may not be pushable idempotently: an alert may have no stable key to find it again (ids minted on every POST, names not unique), or an update may reset its state or repeat window so every apply re-fires or re-notifies. Then the ADR 0046 pattern does not carry over to alerts. Settled by spike:openobserve-alerts/3: destinations and templates are keyed by name; alerts are not unique by name but are found by exact match in `?alert_name_substring=`, and `GET` by id returns every field sent, so a diff finds an unchanged alert. Absorbed: a same-body PUT resets the silence window and re-notifies, so the push **MUST** skip unchanged alerts.
