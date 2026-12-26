---
type: node
title: ubuntu, the observability node
description: "The Raspberry Pi 4B (192.168.2.47), whose Nomad hostname is the generic ubuntu, runs Prometheus, the OCI registry, the nightly ACME renewal, Dex, otel-postgres and the nightly GCS backups. Its address is the scrape source that most service firewall rules admit, so moving the monitoring stack means rewriting rules on every node, and losing it stops the metrics every OpenObserve dashboard and metric alert reads."
tags: [node, ubuntu, raspberry-pi, arm64, prometheus, registry, acme, backups]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: inventory
    resource: bootstrap/inventory/cluster.ini
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: apps-services
    resource: deployments/applications/services.tf
  - id: registry-jobspec
    resource: deployments/applications/services/registry.hcl
  - id: acme-jobspec
    resource: deployments/infrastructure/services/acme.hcl
  - id: alloy-jobspec
    resource: deployments/infrastructure/services/alloy.hcl
  - id: registry-added
    resource: deployments/applications/services/registry.hcl
  - id: backup-postgres-jobspec
    resource: deployments/infrastructure/services/backup-postgres.hcl
  - id: backup-s3-jobspec
    resource: deployments/infrastructure/services/backup-s3.hcl
  - id: restore-s3-jobspec
    resource: deployments/infrastructure/services/restore-s3.hcl
---

# ubuntu, the observability node

`ubuntu` is a Raspberry Pi 4B whose hostname was never changed from the
distribution default. A constraint reading `value = "ubuntu"` means this
board. The cross-node picture is [node placement](/nodes/placement.md).

| Fact | Value | Source |
|---|---|---|
| Names | inventory `raspberry_pi_4b` (also its Consul node name), Nomad `ubuntu`, SSH user `raspberry`. Comments call it `rpi4b` | `bootstrap/inventory/cluster.ini` |
| Address | `192.168.2.47` | same |
| Board | Raspberry Pi 4B (from the inventory name) | same |
| OS and arch | Ubuntu noble, arm64 | U1 plan |
| CPU, RAM | 4 CPUs. 2.6 GiB available on 2026-08-22, before a trace store and the registry arrived on 2026-09-01. The trace store has since left. Total not recorded | SY1 plan review |
| Nomad | client, pool `default`, no node class, worker reservation | [placement](/nodes/placement.md) |
| Tailnet | not on it, `tailscaled` stopped | `bootstrap/playbooks/configure_tailscale.yml` |

## What runs here

Every job below is pinned by a literal `value = "ubuntu"` in its jobspec.

| Job | Ports | Why here |
|---|---|---|
| `prometheus` (1000 MHz, 1024 MB) | 9090 | The monitoring stack was planned for firebat and shipped here. [The original build plan](/components/monitoring-stack.md) records the change. |
| `registry` (100 MHz, 256 MB) | 5000, debug 5001 | Stateless, so placement was a capacity question. firebat refused it, and next to SeaweedFS it would save nothing (`registry.hcl`, commit `f1091dc`). See [container registry](/components/container-registry.md). |
| `dex` (100 MHz, 64 MB) | 5556, telemetry 5558 on `127.0.0.1` | Stateless, and orangepi4a beside OpenObserve had about 8 MB of Nomad memory left on 2026-12-11. Reached only through the edge. See [Dex](/components/dex.md). |
| `otel-postgres` (100 MHz, 128 MB) | none | Scrapes firebat's Postgres for OpenObserve's Infra > Databases page. firebat's CPU is fully reserved; the operator moved it here from jetson-orin-nano on 2026-12-11. See [OpenObserve](/components/openobserve.md#the-databases-page). |
| `acme` (periodic, 04:00 daily) | none | Pinned with its `acme_lego_state` volume. See [the ACME job](/components/acme-certificate-job.md). |
| `backup-postgres` (02:00, 700 MHz, 768 MB), `backup-s3` (03:00, 1000 MHz, 512 MB) | none | Moved from radxa-dragon-q6a on 2026-12-14: Nomad had no memory left there, and every run from 2026-12-10 sat pending on "Dimension memory exhausted". The dump is staged on this node's SD card before upload. See [GCS backups](/components/gcs-backups.md). |
| `restore-s3` (1000 MHz, 512 MB), only when dispatched | none | Pinned beside the backup jobs it undoes. See [GCS backups](/components/gcs-backups.md). |

The system jobs `node-exporter`, `alloy` and `otel-hostmetrics` run here
too. `registry.hcl` put the node's commitment at about 3050 MHz and 2.7 GB,
before Grafana's 500 MHz and 256 MB, the trace store's 500 MHz and 768 MB,
and Loki's 500 MHz and 512 MB were removed on 2026-12-11. Summed from the
jobspecs on 2026-12-14, reservations come to about 1.9 GB steady, 2.6 GB
while `backup-postgres` runs, and 3.2 GB if it overlaps `backup-s3`. Workers
keep 512 MB for the host. A `restore-s3` dispatched during that window would
not fit, and the backup child would stay pending until the restore ends.

Host volumes: `prometheus_data` (5 to 50 GiB) and `acme_lego_state` (100 MiB
to 1 GiB).

## Firewall rules that name this node

| Rule | Where |
|---|---|
| Worker base ports from `192.168.0.0/16` | `bootstrap/playbooks/configure_network.yml` |
| `prometheus` 9090 from `.47` and `.30`, `node_exporter_ubuntu` 9100 from `.47` | `deployments/infrastructure/services.tf` |
| `nomad_pack_applications_ubuntu` 8080 from the LAN and the tailnet. No job here listens on 8080 | same |
| `registry` 5000 from `.30`, `dex` 5556 from `.30` | `deployments/applications/services.tf` |

`192.168.2.47` is also the source address that Prometheus scrapes from, so
rules on the other nodes admit it: node-exporter on all five, postgres_exporter
on firebat, embark on the Jetson, NATS's exporter, OpenViking and agentgateway
on radxa, and OpenObserve on orangepi4a. Moving Prometheus off this node means
rewriting each of those.

## What dials it by literal address

- Prometheus's own scrape targets and HAProxy's `registry` backend.
- `docs/reference/monitoring.md` and `docs/how-to/reach-prometheus-directly.md`
  tell users to reach Prometheus at this address.

## Quirks and traps

- **Alloy's OTLP ports are 4319 and 4320.** Another job held 4317 and 4318
  here when Alloy arrived, and a system job that claims a held port fails to
  place on that node. Every producer now sends to 4319 and 4320.
- **Rules outside `user.rules`.** N1 found live ufw rules here, Grafana's
  (since removed) among them, that were in the chain and not in the file, so any ufw write
  could drop them. See
  [ufw rules outside user.rules](/practices/ufw-rules-outside-user-rules.md).
- **Alerts run elsewhere, on metrics from here.** OpenObserve on orangepi4a
  evaluates every alert, on metrics Prometheus here remote-writes. If this node
  stops, `PrometheusDown` fires on the missing `up{job="prometheus"}`, and
  every other metric alert goes quiet.

## If ubuntu goes down

- No new metrics in OpenObserve, so its metric dashboards go flat and only
  `PrometheusDown` fires. Logs and traces from the other nodes still reach
  OpenObserve, but this node's own logs stop.
- The registry stops: embark cannot pull a model on its next start, and
  registry-ui shows nothing.
- The nightly backups do not run, and `BackupPostgresMissed` and
  `BackupS3Missed` fire within a day.
- Dex stops, so Login with SSO to OpenObserve fails. Its root password still
  works.
- otel-postgres stops, so OpenObserve's Infra > Databases page goes flat.
- Certificate renewal stops. `run --renew-days 30` gives about 30 days
  before the edge certificate expires and every lab name fails together.

Related: [the observability pipeline](/components/observability-pipeline.md),
[host volumes](/components/host-volumes.md),
[the host firewall](/components/host-firewall.md).

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- `.loop/verdicts/SY1-switchyard-deployment.plan-validator.snapshot.md` as of commit `3ec5d1e`, since deleted
- loop ticket `N1-netsec-restrict-prometheus-loki-to-cluster` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `U1-upgrade-pin-hashistack-versions` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
