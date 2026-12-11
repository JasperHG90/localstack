---
type: plan
title: 'Plan: grafana-loki-removal'
description: Remove Grafana now, on the operator's order, after checking every Grafana dashboard and alert has an OpenObserve twin; keep Loki for a follow-up; move the alert bot token to a neutral Vault path; bring the dash up to date.
slug: grafana-loki-removal
status: draft
epic: grafana-to-openobserve
depends_on: [openobserve-logs, openobserve-service-dashboards, openobserve-log-dashboards, openobserve-alerts, openobserve-watcher]
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:31:01+00:00'
---

# grafana-loki-removal

Relayed from: operator, 2026-12-11: "The dash is outdated. Grafana still
there. Needs to be removed. Grafana needs to be removed too." and "GET THIS
DONE".

## Intent

The operator decided on 2026-12-09 to move everything off Grafana to
OpenObserve and retire Grafana and Loki. The stub this plan grew from held a
7-day soak before removal. **On 2026-12-11 the operator ordered Grafana
removed now, so the soak gate is dropped.** In its place, a check made before
removal: every Grafana dashboard and alert has an OpenObserve twin already,
built by the done tickets `openobserve-service-dashboards`,
`openobserve-log-dashboards`, `openobserve-alerts`, `openobserve-watcher` and
`openobserve-metrics-dashboards`.

**The twin check, run 2026-12-11 against `main` at `e8c81318e`.** Grafana
provisions 13 dashboards from `deployments/infrastructure/services/grafana/`
and 35 alert rules from its `alert-rules.yaml`. All 13 dashboards have a file
of the same name in `deployments/applications/openobserve/dashboards/`
(bifrost, cluster-overview, embark, ingress, logs, nats, node-detail, nomad,
openviking, postgres, retrieval-quality, seaweedfs, services). 32 of the 35
rules have an OpenObserve alert of the same name in
`deployments/applications/openobserve/alerts/`. The gap is the three Tempo
rules, `TempoMemoryHigh`, `TempoOOMKilled` and `TempoTracesDropped`, which
`openobserve-alerts` left out on purpose because `tempo-removal` retires
Tempo. They are not ported here. Until `tempo-removal` runs, Tempo has no
alert, and the report says so.

**Removal of Grafana.** `nomad_job.grafana` and
`deployments/infrastructure/services/grafana.hcl` with its `grafana/` folder
(13 dashboards and `alert-rules.yaml`); the `grafana_data` host volume; the
Terraform-written Vault paths `default/grafana/admin` and
`default/grafana/oidc` with `random_password.grafana_admin`; the OIDC client
`vault_identity_oidc_client.grafana`, its `allowed_client_id` and its entry in
`local.oidc_provider_client_ids`; the edge route (the `is_grafana` ACL and
`backend grafana` in `deployments/infrastructure/services/haproxy.hcl`); the
`grafana` entry of the infrastructure firewall map, plus a live
`ufw delete` of its two port-3000 rules on ubuntu, since removing an entry
never removes the rule (`.okf/components/terraform-roots.md`); and the
infrastructure variables only Grafana read, `telegram_alert_chat_id` and
`bifrost_unmonitored_keys`. Comments elsewhere that name Grafana as a live
thing are corrected: the `.tf` comments, jobspec comments in `embark.hcl`,
`loki.hcl` and `tempo.hcl`, and the `monitor.py` docstring. `alloy.hcl` is not
touched. The two removed variables leave
`deployments/infrastructure/vars/prod.tfvars.example`.

Tests that read Grafana's files keep their guard on a frozen copy:
`new:cli/tests/fixtures/grafana_parity.json` holds each Grafana rule's group,
`for`, severity, component, summary and description, and each Grafana
dashboard's panel titles by datasource, generated once from `main` before the
files go. `cli/tests/test_openobserve_alerts.py` and
`cli/tests/test_openobserve_dashboards.py` read it instead of the Grafana
folder. `cli/tests/test_observability_s3_clients.py` checks the SeaweedFS
alerts and dashboard in OpenObserve instead of Grafana.
`cli/tests/test_openobserve_watcher.py` and `cli/tests/test_openobserve_alerts.py`
pin the new token path. `cli/tests/test_no_minio.py` drops its
`alert-rules.yaml` allowance. `cli/tests/test_grafana_openobserve_links.py` is
deleted with the derived fields it tests. Captured fixtures under
`cli/tests/fixtures/capture/`, `cli/tests/fixtures/haproxy_cfg.py` and the TUI
snapshots are history and stay.

**The alert bot token moves.** OrangeClusterAlertBot's token is hand-written
at `default/grafana/telegram` and read by `terraform_data.openobserve_alerts`
and `ephemeral.vault_kv_secret_v2.grafana_telegram` in the applications root.
It moves to `default/alerting/telegram`, a path named after what it is for
and owned by no job. The live order matters: copy the value to the new path
with `vault kv put`, apply the applications root so both readers use it, then
delete the old path with `vault kv metadata delete`. No job's workload policy
reads either path; the push script and the copy run with the operator's
token.

**Loki stays, for now.** The operator named only Grafana. Grafana was Loki's
only reader in the cluster, but the SSH-tunnel route in
`docs/how-to/reach-prometheus-or-loki-directly.md` still reads Loki's API,
removing Loki also deletes its bucket and 30 days of logs, and
`nomad-log-job-label` is editing `deployments/infrastructure/services/alloy.hcl`
at the same time. So this ticket leaves `nomad_job.loki`, its volume, bucket,
credential and Alloy's `loki.write` untouched, and a follow-up ticket
(`loki-removal`) removes them. Before landing, the branch is rebased on `main`
and keeps both tickets' changes to `alloy.hcl`.

**`tempo-removal`'s Grafana pieces happen here.** Its stub lists the Tempo
datasource in Grafana's jobspec, the Tempo panels in Grafana's OpenViking
dashboard and the Tempo rules in its alert rules file. They go with the files; that stub
drops them.

**The dash.** `deployments/applications/services/dash/tiles.json` loses the
`grafana` tile. The `alerting` tile watches the `openobserve` job and links to
OpenObserve's alert list, with its text saying OpenObserve sends the alerts and
`openobserve-watcher` reports OpenObserve itself going down. The `seaweedfs`
tile links to OpenObserve's dashboard list (OpenObserve mints dashboard ids, so
no link can name one dashboard). Every tile text that sends the reader to
Grafana is rewritten: Tempo's "through Grafana's Tempo datasource",
Prometheus's "through Grafana's Prometheus datasource", the alerting tile's
"grafana alerts to telegram". The `openobserve` tile's description grows to
logs, traces, dashboards and alerts. The live job list (read 2026-12-11 with
`localstack service` and `nomad job allocs`) matches every remaining tile's job
and node. A test fails when `tiles.json` names Grafana again.

The frontend names Grafana too: the footnote in
`applications/dash/frontend/index.html` says "Per-service history and latency
live in Grafana." That text is baked into the `dash-frontend` image, so it
becomes "live in OpenObserve", `dash_frontend_version` in
`deployments/applications/services.tf` goes from 0.3.0 to 0.3.1, and the image
is built and pushed with `just rebuild-frontend` in `applications/dash/`, the
path `docs/how-to/rebuild-the-dash-images.md` gives, before the applications
apply. The backend image does not change.

**Knowledge.** A draft decision record: Grafana is removed without the soak,
OpenObserve is the only dashboard and alert UI, Loki waits for its own ticket.
Every `docs/` page and `.okf/` page (summary, components, architecture,
nodes, practices that state current state) that describes Grafana as running,
or names the old token path, is updated; the two Grafana sign-in how-tos are
deleted. Accepted decision records and `.okf/log.md` are history and stay.
`kmctl check` passes.

**Applied live.** Both roots from saved, checked plans (the path in
`.claude/skills/onboard-repo/SKILL.md`): infrastructure first, then
applications.

The outcome that shows it worked: `nomad job status grafana` finds no job,
`https://grafana.lab.orangecluster.nl` no longer reaches a Grafana backend,
a test message sent with the token read from `default/alerting/telegram`
reaches the alert chat, the dash shows no Grafana tile, and
`grep -ril grafana deployments scripts cli/src applications` finds only
comments that describe history.

## Problems

- P1: Grafana still runs beside OpenObserve, doing work OpenObserve now does, with its own memory, volume, route, OIDC client and alerts
- P2: The dash still points at Grafana and describes the cluster as it was before OpenObserve

## Goals

- G1: OpenObserve is the only place to read dashboards and alerts, and nothing Grafana exists only for is left behind
- G2: The dash describes the cluster as it runs today

## Outcomes

### O1: Every Grafana dashboard and alert has an OpenObserve twin, checked before removal, with the gap listed
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `new:cli/tests/fixtures/grafana_parity.json`, `cli/tests/test_openobserve_alerts.py`, `cli/tests/test_openobserve_dashboards.py`, `cli/tests/test_observability_s3_clients.py`
- checked by: the twin count in this plan's Intent, and the OpenObserve tests checking the 13 dashboards and 32 alerts against the frozen copy without reading Grafana's files
- seen by: operator

### O2: Grafana and everything that exists only for it are removed, and the alert bot token reads from a neutral path
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/infrastructure/services.tf`, `deployments/infrastructure/services/grafana.hcl`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/identity.tf`, `deployments/infrastructure/variables.tf`, `deployments/infrastructure/vars/prod.tfvars.example`, `deployments/infrastructure/services/haproxy.hcl`, `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `deployments/applications/services/embark.hcl`, `deployments/applications/services/tempo.hcl`, `new:cli/tests/test_grafana_removed.py`, `cli/tests/test_grafana_openobserve_links.py`, `cli/tests/test_openobserve_watcher.py`, `cli/tests/test_no_minio.py`, `cli/src/localstack_cli/commands/monitor.py`
- checked by: a CLI test that no Terraform file, jobspec or edge config defines Grafana and both readers use `default/alerting/telegram`, `terraform plan` in both roots listing only Grafana resources destroyed and the token path changed, the CLI suite, `just pre_commit`, and live checks after apply
- seen by: operator

### O3: The dash shows no Grafana tile and no tile text points at Grafana
- kind: behaviour
- goal: G2
- fixes: P2
- needs: O2
- touches: `deployments/applications/services/dash/tiles.json`, `applications/dash/frontend/index.html`, `deployments/applications/services.tf`
- checked by: a CLI test that `tiles.json` and the frontend name no Grafana, the alerting tile watches `openobserve`, and the frontend tag moved past 0.3.0; the pushed image; and the live dash after apply
- seen by: operator

### O4: The decision is recorded and docs and knowledge describe the cluster without Grafana
- kind: support
- goal: G1
- fixes: P1
- needs: O2
- touches: `.okf/summary.md`, `.okf/components/*.md`, `.okf/architecture/*.md`, `.okf/architecture/cluster-c4/*.drawio`, `.okf/nodes/*.md`, `.okf/practices/*.md`, `docs/reference/*.md`, `docs/how-to/*.md`, `docs/explanation/*.md`, `docs/how-to/sign-in-to-grafana.md`, `docs/how-to/sign-in-to-grafana-without-vault.md`, `README.md`
- checked by: `kmctl check`, and a reviewer reading the changed pages
- seen by: operator

### O5: Loki is removed by its own ticket
- kind: follow-up
- goal: G1
- fixes: P1
- needs: O2
- touches: `deployments/applications/services/loki.hcl`
- checked by: a `loki-removal` ticket registered as a stub
- seen by: operator

## Could invalidate this plan

- none
