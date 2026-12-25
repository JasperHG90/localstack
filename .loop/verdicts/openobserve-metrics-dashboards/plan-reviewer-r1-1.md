---
type: verdict
title: 'Verdict: openobserve-metrics-dashboards plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-metrics-dashboards: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T14:12:51+00:00'
slug: openobserve-metrics-dashboards
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

R1 is settled: spikes 1 and 3 show that remote_write with an ingest-only token works, that the token gets 401 on every read API, and that a 2-minute outage is backfilled. The query half of R2 is also settled: spike 4 ran all 36 lowercased exprs and every one returned data. The repo facts the plan rests on hold. Two load risks are still open. Memory is checked against the host's free memory when the real cap is the job's 1024 MB limit (p1). The 10 GB/day stop line has no fallback and conflicts with G1's 'every sample' (p2). Neither needs a rethink, but both need a revised plan.

## Checked

- Spikes 1 to 4: README outcome, run.json exit codes, and the tail of stdout. Spike 1 exited 2 only on the uppercase-name issue, which spike 2 explains and spike 4 resolves.
- prometheus.hcl: the job has `vault {}`, the template already reads `default/prometheus/bifrost-admin`, and `change_mode = signal` lets a token patch reload the config. infrastructure/secrets.tf documents that the policy grants `default/prometheus/*`, and the `alloy_openobserve` placeholder pattern is there to copy.
- applications/secrets.tf `terraform_data.openobserve_alloy_token` and scripts/openobserve_mint_ingest_token.sh both take the token name and KV path as arguments, so a second resource named `prometheus` fits.
- Firewall: applications/services.tf allows 192.168.2.47 (ubuntu) to reach port 5080.
- Dependency: tempo-to-openobserve O2 creates `deployments/applications/openobserve/dashboards/` and `scripts/openobserve_push_dashboards.sh`, which pushes every JSON file in the folder. depends_on lists that ticket.
- openobserve.hcl: memory = 1024, ZO_COMPACT_DATA_RETENTION_DAYS = 30, disk cache 4096 MB. nodes/orangepi4a.md: about 680 MB unallocated, and memory is the node's stated limit.
- Problems, Goals and Outcomes match the prose. O2 needs O1 because its check needs data. Labels and values keep their case, per spike 2.

## Findings

- p1: the memory stop line compares against host free memory, but the binding limit is the job's 1024 MB cap. An OOM kill would also take down trace ingest. A spike should measure OpenObserve's RSS at about 10k and 20k series.
- p2: the plan's own figures put the 10 GB/day stop line at about 17.5k series, which is plausible for this cluster. There is no decided fallback, and the natural one (a keep-list) contradicts G1 'every sample'. The 30-day retention cost on SeaweedFS should be stated as accepted.

## Notes

The intent says remote_write 'retries and queues' while the placeholder stands. Prometheus drops batches that get a 4xx other than 429, so samples sent before the real token arrives are lost, not queued. The window lasts one apply and nothing depends on it, so this is not a finding. Dashboard template variables ($exported_job and the like) were replaced with .* in spike 4. How OpenObserve handles PromQL variables is a build detail.
