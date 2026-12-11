---
type: eval
title: 'Eval: tempo-removal'
description: 'Definition of done for tempo-removal: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:45:02+00:00'
slug: tempo-removal
signoff:
  signer: delegated:jasperginn@gmail.com/tempo-removal-driver
  hash: 4142224b6b0f042f58d0d24540d4d528593493dfa7068bef3320659756fb8e56
  at: '2026-12-11T11:45:02+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: No Terraform root or jobspec defines Tempo: no nomad_job.tempo, no tempo.hcl, no tempo_data host volume, no tempo bucket, IAM role, Vault credential or firewall entry.
  Fails when: any of nomad_job "tempo", deployments/applications/services/tempo.hcl, the tempo_data volume, a tempo key in the storage, seaweedfs_iam, seaweedfs_credentials or firewall maps still exists
- r2: Alloy sends traces only to OpenObserve: no otelcol.exporter.otlp "tempo" block, and otelcol.processor.batch "default" outputs only to otelcol.processor.transform.openobserve.
  Fails when: alloy.hcl still holds a tempo exporter, or the batch processor's traces list is anything other than the OpenObserve transform alone
- r3: Prometheus no longer scrapes Tempo.
  Fails when: prometheus.hcl still has a tempo job_name or targets 192.168.2.47:3200
- r4: Outside history (decision records, .okf/log.md, .loop/, spike and ticket names, links to decision records, the frozen Grafana parity record in cli/tests/fixtures/grafana_parity.json and the test that reads it) and words that merely contain the letters (tempfile, Temporal, contemporary), no tracked file under deployments, scripts, cli, docs, .okf, applications or README.md names Tempo.
  Fails when: a tracked file outside that list still mentions Tempo as a word
- r5: The observability C4 diagram no longer shows Tempo, and every diagram still matches the Nomad jobs.
  Fails when: test_cluster_c4 fails because a diagram shows a job that no longer exists or misses one
- r6 (judgment): A draft kmctl decision record says OpenObserve replaces Tempo and that the soak was skipped at the operator's request, and .okf/summary.md no longer names Tempo as running.
  Fails when: no draft record covers the choice, it is not listed in .okf/decisions/index.md, or kmctl check fails
- r7 (judgment): After both roots are applied from main via saved plans, the tempo job is dead or absent, OpenObserve receives new embark and openviking spans, and Alloy logs no exporter errors.
  Fails when: nomad job status tempo shows the job running or pending, no embark or openviking span arrives in OpenObserve after the apply, or Alloy logs an otelcol exporter error after the apply
