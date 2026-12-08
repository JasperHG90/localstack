---
type: verdict
title: 'Verdict: tempo-to-openobserve plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of tempo-to-openobserve: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-08T13:03:55+00:00'
slug: tempo-to-openobserve
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spike 1 shows that OpenObserve SQL can express all five panels. Spike 2 rules out OpenObserve's own plugin. Spike 3 shows that the signed Infinity datasource on Grafana 11.5.2 charts a traces aggregate and fires a provisioned alert. The OpenViking move to Alloy is sound: Alloy is a system job with host networking on 127.0.0.1:4319 gRPC, and OpenViking runs with host networking under a hostname constraint. Two gaps need a revised plan. First, the live trace-link check has no log line to run on (p1). Second, the Grafana-to-OpenObserve credential has no path, policy or touches (p2).

## Checked

- R1 and spike 1: five SQL histogram series over `type=traces` matched the generated data. Attributes become underscored Utf8 columns, so averages need CAST. This settles R1.
- R2 and spikes 2 and 3: the OpenObserve plugin hardcodes `type=logs` and has no backend. Infinity 3.7.1 installs signed on 11.5.2 and needs `allowedHosts`. `/api/ds/query` and `/api/v1/eval` both worked, and the provisioned rule reached firing. This settles R2.
- alloy.hcl: a system job with `network_mode = "host"`, receivers on 127.0.0.1:4319 and 4320, and only the Tempo exporter today. The OpenObserve exporter comes from openobserve-alloy-traces, which this plan lists in depends_on.
- ov.conf.json uses grpc to 192.168.2.47:4317. check_openviking_config.py pins `TEMPO_OTLP`. openviking.hcl uses host networking. embark already uses 127.0.0.1:4319.
- openviking.json has exactly five panels on the tempo datasource. No other dashboard queries Tempo (cluster-overview only names the job in a regex). tiles.json has the ubuntu:4317 tile.
- grafana.hcl: the Loki derived fields point at `datasourceUid: tempo`, and the comment says the link is armed, not live. The job uses `vault {}` with the shared role. services.tf passes secret paths through templatefile.
- Problems, Goals and Outcomes against the prose: O1 to O4 map to the prose, and each is a behaviour that can ship alone. Their needs are sound given depends_on.

## Findings

- p1: O3's live check and r6 depend on a Loki log line that carries a trace_id. No such line exists today (see the claim).
- p2: Grafana's OpenObserve credential has no source the grafana job can read, the root ordering is inverted, O2's touches leave out services.tf, secrets.tf and machine_roles.tf, and a root credential would give every Grafana Editor OpenObserve's admin API.

## Notes

- Not a finding, but worth watching while building: spike 3 ran only one ungrouped count through Infinity. Two of the panels split series by a string column (outcome, operation_name), and two use CAST and approx_percentile_cont. If the backend parser does not split long-format frames into series, a Grafana transformation such as partition-by-values works around it. That holds for panels but may not for alert rules, which O4 avoids because it alerts on Prometheus.
- O4 assumes OpenObserve's `/metrics` is scrapeable and has an ingest counter by stream_type. If not, the fallback is an Infinity count alert, which spike 3 already showed working. That is not plan-breaking.
