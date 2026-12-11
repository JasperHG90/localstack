---
type: verdict
title: 'Verdict: loki-removal plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of loki-removal: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T18:08:53+00:00'
slug: loki-removal
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Both listed risks are settled by spikes that answer them. The Terraform and Alloy claims match the repo, and the targeted, ordered apply cannot roll anything else back. Two facts disagree with the prose and contract. O2's touches leave out several .okf pages that still describe Loki as running (p1). Eval row r3 defines history too narrowly for the mention test to pass without rewriting older ticket names and retired-component pages (p2). Both are small revisions, so the verdict is fail, not reject.

## Checked

- R1 against spike:loki-removal/5 (and the superseded runs 3 and 4). The repo grep finds 18 hits, 17 of them removed by the plan and one an unrelated `~3100 MHz` comment. Consul has no other consumer. Of 33 Nomad jobs, only alloy, loki, seaweedfs and embark match. Loki's own logs show reads tracking Grafana until 10:44Z, then one query at 11:52Z that matches nomad-log-job-label's live check. The spike states its limits: the log window is 30 h, and it cannot see a non-repo job that registers no Consul service. Those limits are acceptable for an operator who has consented to the removal.
- R2 against spike:loki-removal/2. Loki's key lists 16,482 objects (1.30 GiB) and sees only its own bucket. It can put and delete a probe. Spike 1 failed for a `mc pipe` Content-Md5 quirk, as its outcome says.
- Code claims. `loki.write "default"` and its two forwards are in alloy.hcl (lines 108, 146 and 208). The `loki` entry of `local.buckets` (storage.tf:14) holds the writer only. `seaweedfs_credentials` covers loki, registry and openviking. The five port-3100 rules are in the firewall map. `nomad_dynamic_host_volume.loki_data` and the `loki` key of `seaweedfs_keyless_jobs` (used only in seaweedfs IAM config) are as described. The firewall `null_resource` has no destroy provisioner, so step 6 is needed. No Prometheus scrape, bootstrap file or dash tile names Loki. Only the alert text and the dashboard regex in OpenObserve name it.
- Apply order. Stopping Loki (step 2) before emptying the bucket (step 3) means it no longer writes. The bucket is destroyed only after it is empty. The SeaweedFS restart comes last.
- Problems, Goals and Outcomes. One problem, one goal and one behaviour outcome with two support outcomes match the prose. O1 is a read-only check and cannot ship alone. The `needs` are right.

## Findings

- p1: O2's touches miss the nodes pages (firebat, jetson-orin-nano, orangepi4a, radxa-dragon-q6a, placement) and the components terraform-roots, workload-identity-chain and gcs-backups. Each still names Loki as a running job, port or keyless client. The prose includes them under 'every other page', but the facts plan.split reads do not.
- p2: Eval row r3's history list covers only the two current ticket names. edge-proxy.md, tailscale-subnet-router.md and container-registry.md cite older loop tickets whose names contain `loki`. minio.md and plan-premise-sweep.md describe Loki as history. As written, the contract's test fails on these files, or the builder rewrites history to pass it. Settle what counts as history before the eval is signed.

## Notes

`openobserve-dex-signin` is now on main: merge 29ccd1bde and 5844aed59 touch oidc.tf. The plan's 'not on main' premise is stale. The targeted saved plans stay correct either way, so this is not a finding.
