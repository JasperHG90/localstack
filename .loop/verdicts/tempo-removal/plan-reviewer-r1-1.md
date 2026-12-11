---
type: verdict
title: 'Verdict: tempo-removal plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of tempo-removal: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:09:12+00:00'
slug: tempo-removal
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: every trace producer exports to the node-local Alloy. Nothing outside Alloy, Prometheus and Grafana addresses Tempo in the repo. Removing Tempo and its Alloy exporter does not break the OpenObserve path. Two things must be fixed before building. First, the plan has no rule for applying alongside grafana-loki-removal, which shares both Terraform roots and live state, and either ticket can re-create what the other destroyed (p1). Second, O2's touches miss much of the real scope (p2). Problems, Goals and Outcomes otherwise match the prose.

## Checked

- Grepped deployments, scripts, cli, applications, docs, .okf and README.md for Tempo and for 192.168.2.47:3200/4317/4318. The only things that address Tempo are Alloy's exporter (alloy.hcl:246), Prometheus's scrape (prometheus.hcl:146) and Grafana. embark gets 127.0.0.1:4319 (applications services.tf:580). The other hits are comments.
- Every resource the plan names exists: storage.tf:20, secrets.tf:569, applications services.tf:107 and :332, infrastructure services.tf:126 (tempo_data) and :600 (seaweedfs_keyless_jobs), and alloy.hcl:210 (batch outputs).
- Apply-order side effects. Grafana's Tempo alert rules use noDataState OK, so stopping Tempo pages nobody. No Grafana or OpenObserve alert watches up{job="tempo"}. Alloy's batch processor fans out to both exporters, so OpenObserve keeps getting spans while Tempo is down and before the infrastructure apply. Alloy's 4319 receiver port can stay as it is.
- Bucket: there is no force_destroy, and the plan's order (applications root, then infrastructure root, then empty the bucket and apply again) deals with BucketNotEmpty.
- grafana-loki-removal's worktree diff against main: it edits tempo.hcl, send-python-traces-to-tempo.md, both services.tf files, applications secrets.tf and several Tempo-pinning tests. That is the basis for p1.
- Eval rows r1 to r7 against the outcomes.

## Findings

- p1: The two tickets apply the same roots, and the plan has no rule for the order. The second apply, run from a branch without the other's change, re-creates Tempo or Grafana. The list of shared files is also far wider than the three the plan names. Fix with depends_on grafana-loki-removal, or a rule to rebase before every apply and accept no terraform plan that creates anything.
- p2: O2's touches leave out the READMEs, loki.hcl and ov-sync-consumer.hcl (their comment edits re-register both jobs), the ov-sync-consumer and openviking sources, test_openobserve_alerts.py, the new test_tempo_removed.py, and about 20 docs and .okf pages. The keyless-SeaweedFS how-tos use tempo as their worked example.

## Notes

- r7 and the Intent say `nomad job status tempo` finds no job. The nomad provider's purge_on_destroy defaults to false and no job in the repo sets it. After destroy, the job stays listed as dead until Nomad's job GC runs (4h by default). Write the check as "dead or absent", or let the builder run `nomad system gc`.
- The tempo_data dynamic host volume is deleted in the infrastructure apply, after the job stops. If Nomad refuses because the dead job's allocation still claims the volume, a GC run fixes it. The builder will find out at apply time.
- O1 says it touches tempo.hcl, but it is a pre-apply check that changes no file. This is harmless.
