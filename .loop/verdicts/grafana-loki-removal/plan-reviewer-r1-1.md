---
type: verdict
title: 'Verdict: grafana-loki-removal plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of grafana-loki-removal: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T10:31:52+00:00'
slug: grafana-loki-removal
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works. The twin check holds, the token has the two Terraform readers the plan names, the firewall and edge pieces are as described, and the two infrastructure variables are read only by Grafana. No risk listed or found invalidates the plan. Two things need fixing before it goes ahead. First, the dash frontend has a Grafana footnote baked into its image, and the plan's scope and final grep both miss it (p1). Second, the outcomes' touches do not match what will change, so plan.split would cut the ticket on wrong facts (p2).

## Checked

- Twin count. There are 13 Grafana dashboards, and each one has a file of the same name in openobserve/dashboards/. OpenObserve also has an extra openviking-traces.json. I parsed alert-rules.yaml and found 35 titles. All of them except TempoMemoryHigh, TempoOOMKilled and TempoTracesDropped match an alert `name` in openobserve/alerts/*.json. I also read the content of a sample: ScrapeJobMissing covers seaweedfs, and SeaweedFSDown and SeaweedFSDiskError exist.
- Readers of default/grafana/telegram. In the applications root, `terraform_data.openobserve_alerts` (services.tf:435) and `ephemeral.vault_kv_secret_v2.grafana_telegram` (secrets.tf:112) read it. In the infrastructure root, only Grafana's own jobspec reads it (services.tf:796), and that goes with Grafana. The watcher reads its own write-only copy, and changing the ephemeral read's source path does not rewrite that copy. The live order holds: put the new path, apply the applications root, delete the old path.
- Firewall. The infrastructure map's `grafana` entry holds exactly two port-3000 rules. The prometheus rule for .47 to 9090 is still needed, because Prometheus scrapes itself, so keeping it is correct.
- Edge. haproxy.hcl has `is_grafana`, `use_backend` and `backend grafana`. The certificate is the *.lab wildcard, so no certificate change is needed.
- OIDC. The client, its allowed_client_id and the oidc_provider_client_ids entry are where the plan says.
- Variables. In the infrastructure root, only Grafana's services.tf lines read `telegram_alert_chat_id` and `bifrost_unmonitored_keys`. The applications root has its own copies, and they stay. prod.tfvars is untracked, so a leftover value there only raises a warning.
- Outcome facts. needs, kinds and fixes are coherent with the prose. Only the touches are wrong (p2).
- Remaining dash text. I grepped the rest of the repo for Grafana and found the dash frontend footnote (p1). The dash backend tests use their own Grafana fixture, which is harmless.

## Findings

- p1 (missing): applications/dash/frontend/index.html:466 still tells the reader that history and latency live in Grafana. That text ships in the versioned dash-frontend image, so the tiles.json change and the deployments-only grep leave the live dash naming Grafana. Bring the image release and version bump into scope, or exclude the footnote explicitly and register a follow-up.
- p2 (premise): the touches miss files that will change: two tests that break, prods.tfvars.example, the places that name the token path, and most of the docs/.okf sweep. They also name two OpenObserve files whose change the prose never describes. plan.split decides on these facts.

## Notes

The plan says 'No job's workload policy reads either path.' Today Grafana's job reads the old path through a template, but that stops once Grafana is gone, so this is not a finding. I see no spike needed. Removing the dynamic host volume after the job is destroyed is a question for apply time.
