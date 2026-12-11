---
type: plan
title: 'Plan: tempo-removal'
description: Remove Tempo now that OpenObserve receives every trace, so Alloy sends spans only to OpenObserve, and record the decision.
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

Relayed from: operator, 2026-12-11: "why is tempo still up? You replaced it
with the openobserve stuff no?" and "GET THIS DONE".

## Intent

`tempo-to-openobserve` moved every trace producer onto Alloy, and Alloy has
written each span to both Tempo and OpenObserve since. This ticket removes
Tempo, which frees its 768 MB reservation on ubuntu
(`deployments/applications/services/tempo.hcl`, `memory = 768`).

**No soak.** The stub held Tempo for a 7-day soak. On 2026-12-11 the operator
asked for Tempo to go now, so the soak gate is dropped. In its place, before
the apply, the builder checks two things and records them in the verdict:
OpenObserve's traces stream holds spans from embark and openviking in the
last hour, and no live job other than Alloy (exporter), Prometheus (scrape)
and Grafana (datasource) points at `192.168.2.47:3200`, `:4317` or `:4318`.
Every producer exports to the node-local Alloy, which
`cli/tests/test_check_openviking_config.py` already pins for OpenViking.

**Grafana is not touched here.** `grafana-loki-removal` deletes
`deployments/infrastructure/services/grafana.hcl` and everything under
`deployments/infrastructure/services/grafana/`, which carry Tempo's
datasource, its five OpenViking panels, its three alerts and its job regex.
This ticket leaves those files alone so the two tickets do not edit the same
lines. Until `grafana-loki-removal` lands, Grafana's Tempo datasource points
at nothing, which breaks only the Tempo panels it is about to delete. Where
both tickets edit a file that survives (`deployments/applications/services/dash/tiles.json`,
`applications/dash/backend/tests/test_tiles.py`,
`deployments/applications/services/embark.hcl`), whichever lands second
rebases and keeps both changes.

**Removal.** `nomad_job.tempo` and
`deployments/applications/services/tempo.hcl`, the `tempo` firewall entry
(`deployments/applications/services.tf`) and the `tempo` bucket with its
IAM and keys (`deployments/applications/storage.tf`), `tempo` from the
`seaweedfs_credentials` set (Vault KV `default/tempo/seaweedfs`,
`deployments/applications/secrets.tf`), the `tempo_data` host volume and the
`tempo` role in `local.seaweedfs_iam`
(`deployments/infrastructure/services.tf`), the `tempo` scrape target
(`deployments/infrastructure/services/prometheus.hcl`), Alloy's
`otelcol.exporter.otlp "tempo"` and its entry in
`otelcol.processor.batch "default"` outputs so traces go only to
OpenObserve, and the comments naming Tempo in
`deployments/infrastructure/services/alloy.hcl`, the `tempo` tile in the
dash, `tempo` in the OpenObserve cluster-overview job regex
(`deployments/applications/openobserve/dashboards/cluster-overview.json`) and
in the SeaweedFS alert text
(`deployments/applications/openobserve/alerts/cluster-health.json`), the
backup note in `deployments/infrastructure/services/backup-s3.hcl`, the Tempo
comments in jobspecs and Terraform that outlive it, the tests that pin Tempo,
`docs/how-to/send-python-traces-to-tempo.md` (`send-traces-to-openobserve.md`
replaces it), the docs and `.okf` pages that name Tempo as running, the
observability C4 diagram (`cli/tests/test_cluster_c4.py` fails on a Nomad job
missing from or extra in a diagram), and a draft kmctl decision record that
OpenObserve replaces Tempo without the soak.

No edge route serves Tempo (`docs/reference/edge-routes.md` says so), so none
is removed.

**Bucket data.** `aws_s3_bucket.seaweedfs` has no `force_destroy`, and the
traces in the `tempo` bucket are also in OpenObserve for every day since
`tempo-to-openobserve`, and expire after 30 days anyway. The apply order is:
the applications root first (the job stops; the bucket's destroy may fail
with BucketNotEmpty), then the infrastructure root (Alloy, host volume, role,
scrape), then, last, the builder empties the `tempo` bucket and applies the
applications root again to drop it. Emptying is the one irreversible step,
and it runs only after Tempo is stopped and traces are seen arriving in
OpenObserve from Alloy with no Tempo exporter.

**Applying beside `grafana-loki-removal`.** Both tickets apply the same two
roots against one live state, and each branch still defines what the other
removes. So this ticket applies only from `main` after `ticket_land`, never
from its worktree, and only from a saved plan
(`.claude/skills/onboard-repo/SKILL.md`, section 4). Each saved plan may
destroy only Tempo's resources and update in place only the jobs whose
jobspec or Terraform this ticket edits (alloy, prometheus, backup-s3,
seaweedfs for its IAM config, loki, ov-sync-consumer, embark, dash), plus the
firewall `null_resource` replacements that run every apply. A plan that
creates anything, or destroys or changes anything else, stops the apply: it
means `grafana-loki-removal` applied from its branch before landing, and this
ticket waits until that lands, rebases, and plans again. A `nomad_job`
destroy leaves the job dead until Nomad's GC, so the check is "dead or
absent". If Nomad refuses to delete `tempo_data` because the dead allocation
still claims it, the builder runs `nomad system gc` and applies again.

Editing comments in `loki.hcl`, `ov-sync-consumer.hcl`, `embark.hcl`,
`backup-s3.hcl` and `alloy.hcl` re-registers those jobs; that is accepted, and
the saved plans list them. The keyless-SeaweedFS how-tos use tempo as their
worked example; they are rewritten around `loki` or `openobserve`, not just
stripped of the word.

The outcome that shows it worked: `terraform plan` in both roots shows no
Tempo resource, `nomad job status tempo` finds the job dead or absent, OpenObserve gets new
embark and openviking spans after the apply, Alloy logs no exporter errors,
and `grep -ril tempo deployments scripts cli docs .okf applications README.md`
finds only history (decision records, `.okf/log.md`, spike citations),
words that contain "tempo" (`tempfile`, `Temporal`, `contemporary`) and the
Grafana files `grafana-loki-removal` deletes.

## Problems

- P1: Tempo still runs as a second trace store beside OpenObserve, holding 768 MB on ubuntu, a bucket, a role, a host volume, firewall rules and an Alloy exporter

## Goals

- G1: OpenObserve is the cluster's only trace store

## Outcomes

### O1: Before the apply, OpenObserve holds recent embark and openviking spans and nothing but Alloy, Prometheus and Grafana reads Tempo
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `nomad job inspect`, `deployments/infrastructure/services/alloy.hcl`
- checked by: an OpenObserve traces search counting spans per service for the last hour, and a grep of the jobspecs and live Nomad job definitions for Tempo's address, both recorded in the verdict
- seen by: operator

### O2: Tempo and everything that exists only for it is removed from both roots, the tests and the docs
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/architecture/cluster-c4.md`, `.okf/architecture/cluster-c4/observability.drawio`, `.okf/architecture/cluster-c4/observability.drawio.png`, `.okf/architecture/deployment-layers.md`, `.okf/components/embark.md`, `.okf/components/gcs-backups.md`, `.okf/components/host-firewall.md`, `.okf/components/host-volumes.md`, `.okf/components/index.md`, `.okf/components/minio.md`, `.okf/components/monitoring-stack.md`, `.okf/components/observability-pipeline.md`, `.okf/components/openobserve.md`, `.okf/components/ov-sync-consumer.md`, `.okf/components/seaweedfs.md`, `.okf/components/terraform-roots.md`, `.okf/components/workload-identity-chain.md`, `.okf/nodes/firebat.md`, `.okf/nodes/index.md`, `.okf/nodes/jetson-orin-nano.md`, `.okf/nodes/orangepi4a.md`, `.okf/nodes/placement.md`, `.okf/nodes/radxa-dragon-q6a.md`, `.okf/nodes/ubuntu.md`, `.okf/proposals/agents-acting-on-behalf-of-a-person-through-vault.md`, `README.md`, `applications/dash/backend/tests/test_tiles.py`, `applications/openviking/Dockerfile.openviking`, `applications/ov-sync-consumer/main.go`, `new:cli/tests/test_tempo_removed.py`, `cli/tests/test_alloy.py`, `cli/tests/test_backup_coverage.py`, `cli/tests/test_no_minio.py`, `cli/tests/test_observability_s3_clients.py`, `cli/tests/test_openobserve_db_metrics.py`, `cli/tests/test_seaweedfs_buckets.py`, `cli/tests/test_seaweedfs_iam_config.py`, `deployments/applications/README.md`, `deployments/applications/openobserve/alerts/cluster-health.json`, `deployments/applications/openobserve/dashboards/cluster-overview.json`, `deployments/applications/secrets.tf`, `deployments/applications/services.tf`, `deployments/applications/services/dash/tiles.json`, `deployments/applications/services/embark.hcl`, `deployments/applications/services/loki.hcl`, `deployments/applications/services/ov-sync-consumer.hcl`, `deployments/applications/services/tempo.hcl`, `deployments/applications/storage.tf`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/services/alloy.hcl`, `deployments/infrastructure/services/backup-s3.hcl`, `deployments/infrastructure/services/prometheus.hcl`, `docs/README.md`, `docs/explanation/README.md`, `docs/explanation/why-monitoring-is-not-behind-the-edge.md`, `docs/explanation/workload-identity.md`, `docs/how-to/README.md`, `docs/how-to/give-a-job-keyless-seaweedfs-access.md`, `docs/how-to/give-an-aws-sdk-go-service-keyless-seaweedfs-access.md`, `docs/how-to/narrow-the-monitoring-firewall-rules.md`, `docs/how-to/send-python-traces-to-tempo.md`, `docs/how-to/send-traces-to-openobserve.md`, `docs/how-to/ship-python-logs-to-loki.md`, `docs/how-to/sign-in-to-grafana.md`, `docs/reference/README.md`, `docs/reference/edge-routes.md`, `docs/reference/gcs-backups.md`, `docs/reference/monitoring.md`, `docs/reference/openviking.md`, `docs/reference/python-observability.md`, `docs/reference/retrieval-quality.md`
- checked by: a CLI test that no Terraform file or jobspec defines Tempo and Alloy's batch processor feeds only OpenObserve, `terraform plan` in both roots listing only Tempo resources destroyed and the jobs that named it updated, `uv run --directory cli pytest` (including `cli/tests/test_cluster_c4.py`), `just pre_commit`, `kmctl check`, the grep in the Intent, and after the apply: the tempo job dead or absent, new embark and openviking spans in OpenObserve, no Alloy exporter errors
- seen by: operator

### O3: A draft decision record says OpenObserve replaces Tempo, without the soak
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `.okf/decisions/index.md`, `.okf/summary.md`
- checked by: `kmctl check` passing with the new draft record listed in `.okf/decisions/index.md`
- seen by: operator

## Could invalidate this plan

- none
