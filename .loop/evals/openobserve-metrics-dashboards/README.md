---
type: eval
title: 'Eval: openobserve-metrics-dashboards'
description: 'Definition of done for openobserve-metrics-dashboards: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T15:00:47+00:00'
slug: openobserve-metrics-dashboards
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 1903640585036c71abe16ffb5428f5e72ffbe88900023e31a1b2dc1fa3141785
  at: '2026-12-09T15:00:47+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Prometheus's config carries a remote_write to OpenObserve's /api/default/prometheus/api/v1/write on orangepi4a with a write_relabel_configs keep rule on __name__ written in Prometheus's own case, and basic_auth whose password comes from Vault at default/prometheus/openobserve (a password_file rendered by a template, never a literal); the infrastructure root writes a non-empty placeholder there with disable_read and ignore_changes like alloy_openobserve; the applications root mints an ingestion token named prometheus with scripts/openobserve_mint_ingest_token.sh into that path on every apply
  Fails when: the remote_write, its URL, its keep rule or its basic_auth is missing, the password is a literal or read from another path, the placeholder is empty or read back into state, or the applications root does not mint a prometheus token into default/prometheus/openobserve
- r2: deployments/applications/openobserve/dashboards holds cluster-overview.json, nomad.json and seaweedfs.json as OpenObserve v8 dashboards with PromQL panels, one per Grafana metrics panel they replace unless the dashboard's description names the panel and why it was left out; every metric name in a PromQL query is lowercase; and the lowercased keep list in prometheus.hcl equals the set of lowercased metric names the OpenObserve dashboards query
  Fails when: a file is missing or does not parse, a Grafana metrics panel has neither a twin nor a named reason, a PromQL query names a metric with a capital letter, or a metric is in the keep list but no dashboard or in a dashboard but not the keep list
- r3: repo hooks, the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r5: no Grafana panel or template variable queries a Nomad metric name Nomad does not emit: nomad_client_allocs_{running,pending,failed,terminal}, any nomad_client_allocs_* name with a _value suffix, nomad_nomad_eval_waiting or nomad_raft_leader_lastContact; per-node allocation counts use nomad_client_allocations_* without an exported_job selector; per-job running counts (Cluster Overview's Service health, the Nomad dashboard) count distinct alloc_id per exported_job over nomad_client_allocs_memory_rss; the exported_job and task_group variables read label_values over nomad_client_allocs_memory_rss; the eval queue uses nomad_nomad_broker_total_waiting
  Fails when: any Grafana panel or variable still names a non-emitted metric, a nomad_client_allocations_* selector filters on exported_job, or a per-job running count or variable reads another source
- r4 (judgment): after the apply, up and node_* series are queryable through OpenObserve's PromQL as root, no metric outside the keep list arrives, the prometheus token gets 401 on that query, Prometheus reports no failed remote_write samples once the token is minted, every panel of the three dashboards draws data with the same shape as its Grafana twin except the event-only restart and OOM panels, the fixed Grafana Nomad panels draw data, and a day later OpenObserve's memory on orangepi4a is recorded in .okf/components/openobserve.md and is under 900 MiB or the limit was raised
  Fails when: the series are missing, an unlisted metric arrives, the token can query, remote_write keeps failing, a panel other than restart or OOM is empty or errors, a fixed Grafana Nomad panel is empty, or the memory figure is missing or over 900 MiB with the limit unchanged
