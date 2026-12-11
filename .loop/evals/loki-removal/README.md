---
type: eval
title: 'Eval: loki-removal'
description: 'Definition of done for loki-removal: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:10:54+00:00'
slug: loki-removal
signoff:
  signer: delegated:jasperginn@gmail.com/loki-removal-driver
  hash: 9028fe089be8b092179b72b6b4ae676f6a1f1ef73c84acfe4a0dbd43d4f2b608
  at: '2026-12-11T18:10:54+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Neither Terraform root defines Loki: no nomad_job.loki and no loki.hcl, no loki_data host volume, no loki bucket or writer in local.buckets, no loki entry in local.seaweedfs_keyless_jobs, no loki in the seaweedfs_credentials set, no loki firewall entry and no port-3100 rule.
  Fails when: any of those resources, entries, files or port-3100 rules is still present in either root
- r2: Alloy writes logs only to OpenObserve: alloy.hcl has no loki.write block and no forward_to naming loki.write; loki.source.journal forwards only to otelcol.receiver.loki.journal; loki.source.file nomad_alloc forwards only to loki.enrich.nomad_job, which forwards only to loki.process.nomad_trace_id, which forwards only to otelcol.receiver.loki.nomad; the nomad-allocs sidecar and discovery.file stay; every other Alloy test still passes.
  Fails when: a loki.write block or forward remains, any source or the enrich stage forwards anywhere else, the nomad-allocs task or discovery.file is gone, or another test in test_alloy.py fails
- r3: Outside history, no scanned tracked file (deployments, scripts, cli, docs, .okf, applications, README.md) names Loki the service. History is decision records, .okf/log.md, the retired MinIO page .okf/components/minio.md, names of loop tickets and spikes that contain loki (grafana-loki-removal, loki-removal, N1-netsec-restrict-prometheus-loki-to-cluster, R10-/R13-rollout-loki-...), captured fixtures and TUI snapshots, the frozen Grafana parity record and the tests that read it, and a line that names Loki in the past tense (was, were, used to, removed, retired, until). Alloy component names (loki.source.*, loki.enrich, loki.process, loki.relabel, otelcol.receiver.loki, loki_attribute_labels) are not Loki. The two comments kept because editing them writes to a running system (embark's config.toml, the rules_hcl heredoc in machine_roles.tf) are allowed by name.
  Fails when: a scanned file outside that history, those past-tense lines and those two named lines mentions Loki
- r4: The observability C4 diagram no longer shows Loki, and every diagram still matches the Nomad jobs; every gate passes.
  Fails when: the diagram still shows Loki, test_cluster_c4.py fails, or just pre_commit, the full cli suite or kmctl check fails
- r5 (judgment): A draft kmctl decision record says OpenObserve is the only log store and Loki's 30 days of logs were deleted on the operator's word of 2026-12-11; .okf/summary.md and the docs no longer describe Loki as running, and the Prometheus tunnel and Python logging how-tos are rewritten for Prometheus only and OpenObserve.
  Fails when: the record is missing or not a draft, or the summary or a doc page still describes Loki as running
- r6 (judgment): Live, applied from targeted saved plans in the order Alloy, Loki job, bucket emptied then destroyed, host volume and SeaweedFS role, then ufw: before any change nothing but Alloy talks to Loki; each saved plan held only this ticket's resources and rolled nothing of openobserve-dex-signin or any other ticket back; afterwards the loki job is dead or absent, every Alloy alloc runs with no write errors in its logs, OpenObserve's nomad stream gets new lines with nomad_job set and its journald stream new lines, the dash serves no Loki tile, the five port-3100 ufw rules and any port-9095 rule on ubuntu are gone, the deleted bucket's object count and size are reported, and a full plan in each root afterwards shows no Loki resource.
  Fails when: any saved plan held another resource, the loki job still runs, an Alloy alloc is down or logs write errors, either OpenObserve stream stops growing or nomad lines lack nomad_job, the dash shows a Loki tile, a port-3100 rule remains, or the deleted size is not reported, or a full plan still shows a Loki resource
