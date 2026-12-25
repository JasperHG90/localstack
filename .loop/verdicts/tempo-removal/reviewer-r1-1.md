---
type: verdict
title: 'Verdict: tempo-removal reviewer round 1'
description: 'reviewer verdict for round 1 of tempo-removal: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:37:33+00:00'
slug: tempo-removal
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The removal is correct and complete in code. Both Terraform roots drop every Tempo resource and nothing still refers to one. Alloy's batch processor now feeds only the OpenObserve transform. The Prometheus scrape, dash tile, OpenObserve regex and alert text are gone, and the tests assert each row's fails_when. The only problems are a few stale facts in .okf and docs: counts that dropped by one, and statements that treat Grafana's Tempo datasource and alerts as already deleted. None of them blocks.

## Checked

- Gates: I ran gate_stamp on the worktree myself. It was green (fingerprint 54a4947f…): pre_commit and cli_tests passed, r1 8 tests, r2 1, r3 1, r4 1, r5 4. `terraform fmt -check -recursive deployments` passed. `scripts/tf_validate.sh` runs inside pre_commit. `kmctl check` passed with one warning (f3).
- Diff base: the branch is 95 commits behind main, so I diffed against the merge-base 80bcacc2, not main. A plain `git diff main` shows main's later openobserve-agent work reversed. This ticket did not make those changes.
- Terraform: `nomad_job.tempo`, `nomad_dynamic_host_volume.tempo_data`, the `tempo` firewall entry, the `tempo` bucket and its writer with `generate_access_key` (and so `aws_iam_access_key.seaweedfs["tempo"]`), `tempo` in `seaweedfs_credentials` and `tempo` in `seaweedfs_keyless_jobs` are all removed. `secrets.tf` indexes `aws_iam_access_key.seaweedfs[each.key]` only over loki, registry and openviking, which still have keys. A `git grep -iw tempo` finds only history, test names that cite spikes, and Grafana files.
- Alloy: the diff is surgical. It removes one exporter block, one list entry and some comment text. The River syntax is valid: `traces = [otelcol.processor.transform.openobserve.input]`, the transform outputs to `otelcol.exporter.otlphttp.openobserve`, and nothing else referred to `otelcol.exporter.otlp.tempo`.
- r1 and r3 (test_tempo_removed.py): these tests check for each resource kind, the jobspec file, the volume name, the bucket key and writer, the keyless key, the credentials set, the firewall key and ports 3200/4317/4318, and the scrape job and target. Each would fail if Tempo came back.
- r2 (test_alloy.py::test_batch_processor_feeds_only_openobserve): asserts no `otelcol.exporter.otlp "` block exists and that the traces list is exactly the OpenObserve transform. It fails on either fails_when condition.
- r4: the test scans git-tracked files for the whole word `tempo` and strips the ticket and spike names and decision-record links first. Its ALLOWED list also exempts test_grafana_openobserve_links.py and test_openobserve_alerts.py. Those two go slightly beyond the row's exemptions, but both only reference the Grafana Tempo rules or the spike name, so I accept them.
- r5: test_cluster_c4 passes. I looked at the PNG and the drawio labels: no Tempo, and Alloy "Forwards traces and logs to" OpenObserve.
- r6 (judgment): ADR 0052 is a draft, is listed in decisions/index.md, records the skipped soak and the operator's order, and states MUST rules. summary.md no longer names Tempo as running. This passes apart from f3 and the port count in f1.
- r7: this row can only be checked after the apply, so I have not judged it.
- Tests changed by the builder: test_tiles.py's new assertions match the OpenObserve tile in tiles.json ("Alloy on your own node", "127.0.0.1:4319"). Dropping test_rename_leaves_the_tempo_leg_raw is right because the r2 test covers that list now. The seaweedfs bucket, iam, no_minio, backup_coverage and s3_clients edits each drop exactly Tempo's part.
- Docs facts: the keyless how-to's claims about ov-sync-consumer match ov-sync-consumer.hcl (S3_ENDPOINT, AWS_WEB_IDENTITY_TOKEN_FILE, AWS_ROLE_ARN) and main.go (`NewSTSWebIdentity("http://"+s3Endpoint…)`, `minio.New(s3Endpoint…)`). `openobserve` is in `seaweedfs_keyless_jobs`. The how-to skeleton still holds. `avg(ov_retrieval_keyword_hits)` matches openviking-traces.json. The 30-day retention matches ZO_COMPACT_DATA_RETENTION_DAYS. embark uses network_mode host. The `#keyless-storage` anchor exists. The grafana.hcl:139 and alloy.hcl:91 line references are right. Grafana's Tempo rules all have noDataState OK, so they will not page once Tempo is gone.

## Findings

- f1 (docs, non-blocking): some counts were not updated. "Ten reserved for application jobs" became nine, but "all seventeen host volumes" in deployment-layers.md:95 and host-volumes.md:29 should now say sixteen. observability-pipeline.md:74 says "All five host volumes", which is now four. ADR 0052 says ubuntu frees three ports, but Tempo held four.
- f2 (docs, non-blocking): the ticket rightly leaves Grafana's files alone, so Grafana still has a Tempo datasource and three Tempo alert rules until grafana-loki-removal lands. Several pages now contradict that. ubuntu.md says "Grafana's two datasources". openobserve.md says the 32 alerts are "one per Grafana rule". observability-pipeline.md and docs/reference/monitoring.md say OpenObserve "sends the same alerts", now without the "except Tempo's three" clause. Either keep the qualifier until grafana-loki-removal lands, or say the Tempo parts of Grafana are dead and going.
- f3 (nit, non-blocking): summary.md is now 503 words, over the 500-word cap. Trim one clause.

## Notes

- The ADR's Context states the O1 pre-apply checks as done: OpenObserve holds recent embark and openviking spans, and nothing else reads Tempo. I cannot verify that offline. The builder should record that evidence before the apply, as the plan asks.
- Because of r4, history pages (minio.md, seaweedfs.md) now say "the trace store" where they meant Tempo, and the R9 evidence line lost its exact ticket name. Before OpenObserve existed, "the trace store" was Tempo, so a reader may misread these. Acceptable, but slightly worse history.
- The branch is 95 commits behind main. Re-run r4 after the rebase, because main may have added new Tempo mentions.
- The loki.hcl comment edit leaves a line over 80 characters ("ov-sync-consumer sets it: aws-sdk-go checks it BEFORE ..."). This is style only, and it sits in a jobspec, so the job re-registers anyway.
