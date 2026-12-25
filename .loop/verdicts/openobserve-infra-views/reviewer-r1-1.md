---
type: verdict
title: 'Verdict: openobserve-infra-views reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-infra-views: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T21:02:42+00:00'
slug: openobserve-infra-views
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says: a podman system job running the pinned contrib collector, host_metrics only, under a hard 128 MB limit with GOMEMLIMIT and memory_limiter, sending six metrics with Alloy's token copied to the job's own KV path. The rendered collector config differs from spike 9's green config only in the three expected places. Gates and eval rows r1 to r7 are green on my own stamp. I found nothing to fix.

## Checked

- Gates: gate_stamp openobserve-infra-views gave green: true, fingerprint 6fe7eeb5..., pre_commit and cli_tests exit 0, r1 (8 tests), r2 (7), r3 (26), r4 (6), r5 (53), r6 and r7 (1100 tests, kmctl check) all passed.
- Escaping: the jobspec holds exactly one `${...}` (openobserve_token_secret), which templatefile fills. It has no `%{` and no other `$`, so Nomad's HCL2 parse sees no stray interpolation, and the collector sees no `${env:}` to expand. I dedented the `<<-EOF` body and diffed it against the CONFIG in spike 9's capped.py. The only differences are the password (Vault template instead of ${env:O2_TOKEN}), host.name (`{{ env "node.unique.name" }}` instead of ${env:NODE_NAME}) and the endpoint (192.168.2.29:5080). Alloy's jobspec already uses `{{ env "node.unique.name" }}` in a Nomad template the same way. Both values sit in single-quoted YAML. Node names and o2oi_ tokens hold no quotes.
- Secret path and policy: vault_kv_secret_v2.otel_hostmetrics_openobserve.path follows the same pattern as alloy_openobserve. The nomad-workloads policy template (bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2) grants secret/data/<namespace>/<nomad_job_id>/*, which matches job id otel-hostmetrics in namespace default.
- uid 10001 reading secrets/config.yaml: Nomad renders template files 0644 by default and gives the task's secrets dir world-traversable permissions. The podman driver mounts it at /secrets, and args point at /secrets/config.yaml. The 0600 trap the repo records (registry.hcl, ov-sync-consumer.hcl) applies to workload identity JWT files, not to template output. Spike 9 also ran as the image user with a bind-mounted config. The image's ENTRYPOINT is /otelcol-contrib, so `args` replaces only the default --config.
- Terraform layout: no new .tf files. The KV placeholder is in infrastructure secrets.tf with disable_read, ignore_changes = [data_json] and token "unset". terraform_data is in applications secrets.tf with depends_on openobserve_alloy_token. The script takes six args, reads both secrets from Vault itself and pipes them on stdin, so nothing secret reaches argv.
- Eval rows: I read every test. r1: the tests check the placeholder name, its non-empty non-token value, ignore_changes and disable_read, that the last two argv strings are the KV path and "alloy", the depends_on set, and that no .result, password or o2oi_ appears in the provisioner. r2: system type, image equal to the digest-only string, no `user`, host network, volumes exactly ["/:/hostfs:ro"], memory = 128, no memory_max anywhere in the task, GOMEMLIMIT. r3: YAML-parsed config with a single receiver and root_path, the enabled set equal to the six, every metric set explicitly, include_virtual_filesystems, mount and fs-type exclusion sets, scrapers exactly cpu/load/memory/filesystem/network (so no disk). r4: the processor order and memory_limiter dict, the attribute keys, values and upsert, a raw regex for node.unique.name, a single exporter with its endpoint and auth, the password template, destination and change_mode, and no deprecated alias (the component-name set check). Each test would fail when its row's fails_when holds. The -k filters select the intended tests.
- Consistency: observability-pipeline.md (eight jobs, five in infrastructure), openobserve.md (resource table, token flow, rotation steps now naming both blocks), deployment-layers.md, cluster-c4.md, docs/reference/monitoring.md and draft ADR 0048 all match the code. The ADR is status: draft, written by kmctl, and rejects the node_* route and the alloy otel engine.
- r8 to r10 are post-apply judgment rows and are not due now. No apply was run.

## Findings

None.

## Notes

The header comment of scripts/openobserve_mint_ingest_token.sh still says it patches the token "for Alloy". That was already out of date once Prometheus started using the script, and this change did not touch the file. Docs/reference/monitoring.md describes the Hosts page as filled, which becomes true only after both applies (r9).
