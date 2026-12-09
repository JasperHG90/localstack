---
type: eval
title: 'Eval: openobserve-service-dashboards'
description: 'Definition of done for openobserve-service-dashboards: 11 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:20:13+00:00'
slug: openobserve-service-dashboards
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: eb0fbd0342616f4165def3999eb0dd65a041b073fecc8d8d5d78f30409f48774
  at: '2026-12-09T20:20:13+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the keep-list test parses prometheus.hcl's write_relabel_configs as one keep over [__name__, job] whose regex keeps http_requests_total and http_request_duration_seconds_bucket only for job embark, every pg_* name only for one of its two scrape jobs (postgres or postgres-exporter), and every other kept name for any job; and a drop over [__name__, le] after the keep that leaves bifrost_upstream_latency_seconds_bucket and SeaweedFS_s3_request_seconds_bucket with +Inf and the one bound nearest each of 0.1, 0.5, 1, 2.5, 5 and 10 s (0.1024, 0.4096, 0.8192, 3.2768, 6.5536, 13.1072 for SeaweedFS)
  Fails when: the keep is split into two keep rules or is not over [__name__, job], either HTTP name is kept for a job other than embark, a pg_* name is kept for both jobs or neither, the le drop is missing, comes before the keep, drops +Inf, keeps more or fewer than seven bounds per thinned histogram, or touches a histogram other than those two
- r2: with the [__name__, job] keep parsed, the lowercased set of kept names equals the set of lowercased metric names the twelve OpenObserve metrics dashboards query, and the remote_write test still finds the keep rule in Prometheus's own case
  Fails when: a name is kept but charted by no dashboard, charted but not kept, the scoped keep entries are not parsed into the set, or the remote_write keep test no longer finds the rule
- r3: a draft decision record written with kmctl's supersede tool supersedes ADR 0047, and its rule covers every OpenObserve view that queries Prometheus metrics (dashboards and alerts): only the names those views query, within a 3,000 live-series budget, a shared name scoped to one job, wide histograms thinned to seven le buckets; ADR 0047's body is unchanged beyond what supersede writes, and kmctl check passes
  Fails when: no draft record has a Supersedes section naming 0047, the record's rule names only dashboards or omits the budget, job scoping or le thinning, 0047 is otherwise edited, or kmctl check fails
- r4: against the fake OpenObserve API, scripts/openobserve_push_dashboards.sh substitutes __BIFROST_UNMONITORED_KEYS__ in each file with the value of its environment variable before comparing, so the stored dashboard holds the value and not the placeholder; a second push of the same file with the same value sends no PUT; the value appears in no argv the script runs and in neither stdout nor stderr
  Fails when: the stored dashboard still holds the placeholder or a different value, the comparison runs on the unsubstituted file so an unchanged dashboard gets a PUT, or the value appears on any command line or in output
- r5: deployments/applications/variables.tf declares bifrost_unmonitored_keys, vars/prod.tfvars.example shows it, and terraform_data.openobserve_dashboards passes it to the push script as an environment variable, never as a script argument
  Fails when: the variable is missing, the example omits it, or the provisioner passes it on the command line or not at all
- r6: deployments/applications/openobserve/dashboards holds bifrost, embark, ingress, nats, node-detail, openviking, postgres, retrieval-quality and services .json as OpenObserve v8 dashboards whose panels are all custom PromQL on stream_type metrics; every Grafana metrics panel of the same-named Grafana file has an OpenObserve panel with the same title or is named in quotes with its reason in the dashboard's description; every metric name in a query is lowercase; tables show one row per series
  Fails when: one of the nine files is missing or does not parse, is not version 8, holds a non-PromQL panel, a Grafana metrics panel has neither a same-titled twin nor a quoted reason, a query names a metric with a capital letter, or a table merges series
- r7: no panel in the nine dashboards queries a curated name the builder found without live series (bifrost_cost_total, consul_catalog_services, consul_raft_peers, consul_health_node_status, openviking_retrieval_requests_total, openviking_retrieval_zero_result_total, openviking_retrieval_latency_seconds_bucket, openviking_embedding_errors_total), except the event-only nomad_client_allocs_restart and nomad_client_allocs_oom_killed, whose panels' dashboards say they stay empty until a restart or OOM kill; and no dashboard defines a template variable
  Fails when: a panel queries one of the listed names, a Nomad event-only panel's dashboard does not say it stays empty until the event, or any of the nine dashboards has a variable
- r8: repo hooks, the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r9 (judgment): before the applications apply, a live Prometheus count of the series selected by the exact keep regex over name and job, after the le drop, is at or under 3,000 and recorded in the verdict, with any name trimmed to fit named there
  Fails when: the count is missing from the verdict, was taken with selectors other than the keep rule's own regex, or is over 3,000
- r10 (judgment): after the applications apply, the nine dashboards are in OpenObserve's folder lab, every kept metric panel draws data over the last 24 hours except the two event-only Nomad panels, the Bifrost key-health panel shows no unmonitored key, and a second apply changes no dashboard
  Fails when: a dashboard is missing from lab, a kept panel other than the event-only ones is empty or errors, an unmonitored key shows or the placeholder reaches OpenObserve literally, or the second apply PUTs a dashboard
- r11 (judgment): a day after the applications apply, OpenObserve's memory from Nomad allocation stats is recorded in .okf/components/openobserve.md and is under 900 MiB, or the keep list was trimmed or the limit in deployments/applications/services/openobserve.hcl raised within orangepi4a's unreserved memory, as the plan says
  Fails when: the memory figure is missing, or it is over 900 MiB with neither the keep list trimmed nor the limit raised, or the limit was raised past orangepi4a's unreserved memory
