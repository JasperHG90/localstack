---
type: verdict
title: 'Verdict: tempo-removal reviewer round 2'
description: 'reviewer verdict for round 2 of tempo-removal: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:55:09+00:00'
slug: tempo-removal
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

This narrow round fixes all three round-1 findings, and the rebase onto main after grafana-loki-removal, nomad-log-job-label and jobspec-bucket-refs broke nothing that this ticket touches. Pass.

## Checked

- Gates: I ran gate_stamp on the worktree myself. It was green at fingerprint 7e6b635e. pre_commit and cli_tests passed, and so did r1 (8 tests), r2 (1), r3 (1), r4 (1) and r5 (4). `kmctl check` reports "all checks passed" with no warnings.
- The diff is `git diff --cached HEAD`, where HEAD is main at 6cdf6c610. The Terraform hunks in applications services.tf and storage.tf and in infrastructure services.tf remove only Tempo's firewall entry, nomad_job, bucket, host volume and keyless role. The conflict resolution brought in no other code change.
- Alloy after nomad-log-job-label: `otelcol.processor.batch "default"` still outputs only `otelcol.processor.transform.openobserve.input`. No `otelcol.exporter.otlp "` block remains.
- r4 test: the allowlist now covers decision records, log.md, the test itself, the frozen `cli/tests/fixtures/grafana_parity.json` and `test_openobserve_alerts.py`. A `git grep -iw tempo` finds only those files, links to decision records, and spike or ticket names.
- Counts: infrastructure/services.tf has 15 `nomad_dynamic_host_volume` resources. That matches "all fifteen" in both deployment-layers.md and host-volumes.md. The observability-pipeline table's four volumes (alloy_data, prometheus_data, loki_data, openobserve_data) match "All four". ADR 0054 says four ports.

## Findings

- f1 resolved: the counts now read fifteen host volumes, four pipeline volumes and four ports, and each matches the code.
- f2 resolved: main has removed Grafana, and the pages no longer describe Grafana datasources or Grafana alert parity as current.
- f3 resolved: summary.md is 500 words, and kmctl check gives no warning.

## Notes

r7 can only be checked after the apply. The plan still requires the pre-apply evidence for O1 to be recorded in the verdict before the apply.
