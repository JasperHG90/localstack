---
type: verdict
title: 'Verdict: openobserve-metrics-dashboards plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of openobserve-metrics-dashboards: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T14:55:45+00:00'
slug: openobserve-metrics-dashboards
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

p1 and p2 are resolved. Memory is now checked against 900 MiB of the 1024 MB job limit, with a way to raise it, and the keep list brings load down to 27 names and about 0.8 GB/day. G1 now says "the metrics the dashboards chart", so it no longer clashes with the keep list. The approach still holds. Three gaps need a revised plan. The keep list and the lowercased dashboard names cannot be "equal" as written (p3). O1's test depends on O2's files, so the split facts are wrong (p4). The Nomad metrics that live Prometheus lacks make O2's check impossible to meet (p5). None of these needs a rethink.

## Checked

- The round 1 verdict and spikes 1 to 4. R1 is settled by spikes 1 and 3. The query half of R2 is settled by spike 4, and the load half now rests on the live measurement plus spike 1's per-sample and memory figures. 27 streams is far below spike 1's 595 streams at 587 MiB.
- I pulled the metric names from the three Grafana dashboards: up, node_cpu/filesystem x3, node_memory_Mem* x2, 12 nomad_* names and 9 SeaweedFS_* names. That makes 27, which matches the plan. Eleven of them have capital letters.
- prometheus.hcl: the nomad job scrapes /v1/metrics on all five nodes. The Nomad client and server templates set publish_allocation_metrics and prometheus_metrics, so why the alloc metrics are missing live is not explained by the repo.
- The dashboards folder holds only openviking-traces.json today. The push script pushes every *.json file in it. cli/tests/test_openobserve_dashboards.py already exists.
- Problems, Goals and Outcomes against the prose: see p4.

## Findings

- p1: resolved. The plan now checks OpenObserve's memory a day after apply against 900 MiB of the 1024 MB Nomad limit, and the way to raise it in openobserve.hcl stays within orangepi4a's unreserved memory.
- p2: resolved. The write_relabel keep list cuts ingest to 27 names, 1,365 live series and about 0.8 GB/day. G1 is narrowed to match, so no stop line is needed.
- p3: Prometheus relabel regexes are case-sensitive and run before OpenObserve lowercases names. A literal "equal" test either drops the SeaweedFS and memory metrics or fails. The plan should name the comparison.
- p4: O1 cannot ship alone, because its keep-list test reads files that O2 creates. plan.split works from these facts, so they must match how the build will run.
- p5: the operator found that most Nomad alloc, raft and eval metrics have no live series. O2's check "every panel draws data" is then false by construction. The plan should decide for those panels: keep them empty and say so in the description, drop them with a reason, or fix the Nomad scrape. That last option would be a separate ticket, since it touches bootstrap/Nomad.

## Notes

P1's clause "Prometheus cannot be replaced by it later" is only partly fixed by a 27-name keep list. That is fine given the victoriametrics stub, but the problem statement could narrow it. The 401-drop window while the placeholder token stands is now stated correctly.
