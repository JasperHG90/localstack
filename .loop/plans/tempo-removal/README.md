---
type: plan
title: 'Plan: tempo-removal'
description: After a 7-day soak shows Tempo and OpenObserve hold the same traces, remove Tempo and record the decision.
slug: tempo-removal
status: draft
depends_on:
- tempo-to-openobserve
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:47:50+00:00'
---

# tempo-removal

Relayed from: none

## Intent

`tempo-to-openobserve` moves every trace producer onto Alloy and rebuilds
Tempo's Grafana views on OpenObserve, while Alloy keeps writing to both stores.
The operator asked that Tempo run side by side with OpenObserve for a while.
This stub holds the end of that: a soak gate, then the removal of Tempo, which
frees its 768 MB reservation on ubuntu
(`deployments/applications/services/tempo.hcl`, `memory = 768`). The operator
promotes it once the soak has run.

**Soak gate.** Tempo keeps receiving until, for 7 consecutive days, for each
of the services embark and openviking, (a) Tempo's search API (`/api/search`,
tag `service.name`) returns at least one trace for that day, (b) at least 99%
of up to 200 of those trace ids per day are found in OpenObserve's traces
stream, and (c) each of the five panels of the "OpenViking traces" dashboard
in OpenObserve returns data for the last 24 hours. The builder runs the two searches and
records each day's counts in the verdict. The gate is those counts, not a
judgement. Bifrost exports no spans today, so it is not in the gate.

**Removal.** `nomad_job.tempo` and
`deployments/applications/services/tempo.hcl`, the `tempo` firewall entry
(`deployments/applications/services.tf`) and the `tempo` bucket
(`deployments/applications/storage.tf`), `tempo` from the
`seaweedfs_credentials` set (Vault KV `default/tempo/seaweedfs`,
`deployments/applications/secrets.tf`), the `tempo_data` host volume and the
`tempo` role in `local.seaweedfs_iam`
(`deployments/infrastructure/services.tf`), the `tempo` scrape target
(`deployments/infrastructure/services/prometheus.hcl`), the Tempo datasource
(`deployments/infrastructure/services/grafana.hcl`), the five Tempo panels in
`deployments/infrastructure/services/grafana/openviking.json`, Alloy's Tempo exporter
and the comment naming Tempo on its port block
(`deployments/infrastructure/services/alloy.hcl`), the three Tempo alerts
(`TempoMemoryHigh`, `TempoOOMKilled`, `TempoTracesDropped`) in
`deployments/infrastructure/services/grafana/alert-rules.yaml`, `tempo` in the
cluster-overview job regex
(`deployments/infrastructure/services/grafana/cluster-overview.json`), the
backup note in `deployments/infrastructure/services/backup-s3.hcl`, the Tempo
comments in `deployments/applications/services/embark.hcl`, the tests that
pin Tempo, the docs and `.okf` pages that name it, the observability C4
diagram (`cli/tests/test_cluster_c4.py` fails on a Nomad job missing from or
extra in a diagram), and a draft kmctl decision record for replacing Tempo
with OpenObserve, which also records the move of trace views into OpenObserve dashboards and the soak
gate. `aws_s3_bucket.seaweedfs` has no `force_destroy`, so the bucket is
emptied before the apply that drops it.

The outcome that shows it worked: `terraform plan` in both roots shows no
Tempo resource, and `grep -ril tempo deployments scripts cli docs .okf` finds
only history (decision records, `.okf/log.md`).

## Problems

- P1: Tempo still runs as a second trace store beside OpenObserve, holding 768 MB on ubuntu, a bucket, a role, a host volume, firewall rules and three alerts

## Goals

- G1: OpenObserve is the cluster's only trace store, reached only after both stores agreed for 7 days

## Outcomes

### O1: The soak gate passes: 7 days of embark and openviking trace ids matching in both stores
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/tempo.hcl`
- checked by: daily counts from Tempo's `/api/search` and OpenObserve's traces search recorded in the verdict, meeting the thresholds in the Intent for 7 consecutive days
- seen by: operator

### O2: Tempo and everything that exists only for it is removed from both roots, the tests and the docs
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/applications/services.tf`, `deployments/applications/services/tempo.hcl`, `deployments/applications/storage.tf`, `deployments/applications/secrets.tf`, `deployments/applications/services/embark.hcl`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/services/alloy.hcl`, `deployments/infrastructure/services/prometheus.hcl`, `deployments/infrastructure/services/grafana.hcl`, `deployments/infrastructure/services/grafana/alert-rules.yaml`, `deployments/infrastructure/services/grafana/cluster-overview.json`, `deployments/infrastructure/services/grafana/openviking.json`, `deployments/infrastructure/services/backup-s3.hcl`, `cli/tests/test_observability_s3_clients.py`, `cli/tests/test_seaweedfs_buckets.py`, `cli/tests/test_seaweedfs_iam_config.py`, `cli/tests/test_no_minio.py`, `cli/tests/test_backup_coverage.py`, `docs/reference/monitoring.md`, `docs/reference/edge-routes.md`, `docs/how-to/send-python-traces-to-tempo.md`, `docs/how-to/narrow-the-monitoring-firewall-rules.md`, `.okf/components/observability-pipeline.md`, `.okf/components/monitoring-stack.md`, `.okf/nodes/ubuntu.md`, `.okf/nodes/placement.md`, `.okf/architecture/cluster-c4.md`, `.okf/architecture/cluster-c4/observability.drawio`, `.okf/architecture/cluster-c4/observability.drawio.png`
- checked by: `terraform plan` in both roots listing only Tempo resources as destroyed, `uv run --directory cli pytest` (including `cli/tests/test_cluster_c4.py`), `just pre_commit`, `kmctl check`, and `grep -ril tempo` over the tree finding only history
- seen by: operator

### O3: A draft decision record says OpenObserve replaces Tempo, with the dashboard choice and the soak gate
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `.okf/decisions/index.md`, `.okf/summary.md`
- checked by: `kmctl check` passing with the new draft record listed in `.okf/decisions/index.md`
- seen by: operator

## Could invalidate this plan

- none
