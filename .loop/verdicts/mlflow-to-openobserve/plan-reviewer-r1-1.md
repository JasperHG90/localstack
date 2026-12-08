---
type: verdict
title: 'Verdict: mlflow-to-openobserve plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of mlflow-to-openobserve: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-08T15:05:36+00:00'
slug: mlflow-to-openobserve
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds up. All three listed risks have solid evidence behind them, and the plan does not block `tempo-to-openobserve`. One fact is wrong: O1 is marked as a behaviour that can ship alone, but two repo tests fail the moment its jobs and SeaweedFS role land, and the files that fix them are either in O2 or in no outcome at all. That is a revision, not a rethink.

## Checked

- Risk 1 (keyless storage): spike 3's README, stdout and probe. object_store 0.14.2 `from_env()` called AssumeRoleWithWebIdentity over HTTPS at `https://s3.lab.orangecluster.nl`, and the temporary credentials signed GETs that the role's policy allowed or denied as written. I fetched OpenObserve v1.2.0 `src/infra/src/storage/remote.rs`. `init_aws_config` uses `AmazonS3Builder::from_env()` and sets keys only when they are non-empty, as the plan says. `check_s3_config` in `src/config/src/config.rs` does not require an access key. The STS call uses a Vault token rather than a Nomad token, but that only changes which provider issued it. SeaweedFS's `nomad` provider already accepts Nomad tokens for tempo, loki, registry and ov-sync-consumer. Writes and LIST rest on the generated `s3:*` per-job policy in `local.seaweedfs_iam` (deployments/infrastructure/services.tf), the same one those jobs use.
- Risk 2 (LLM view): spike 1 shows the opensource build serves llm-insights and sessions with `featureKey:null`, and the session API grouped gen_ai spans.
- Risk 3 (room): spike 2 shows 2024 MB / 9128 MHz unallocated once MLflow leaves, against a 1024 MB reservation and a measured peak of 475 MiB.
- Both roots and apply order: the role goes in the infra root (`seaweedfs_keyless_jobs`) and the bucket in the apps root (`local.buckets`, with empty writers/readers like `ov-sync`), so infra applies first, as with tempo and loki. The infra change re-renders the seaweedfs job, as earlier keyless additions did. `test_backup_coverage` is unaffected if the bucket stays off the durable list.
- ADR 0009: its rule is that a web UI goes down rather than stays up without a login gate. oauth2-proxy plus OpenObserve's own login meets it. registry-ui is precedent for a host-network port next to an oauth2-proxy gate.
- Downstream `tempo-to-openobserve` needs OpenObserve reachable on a LAN port (Grafana's `allowedHosts` at `:5080`, the users API at apply time) and a root credential in the apps root. This plan allows both, because OTLP ingest needs a LAN port anyway.
- Eval rows r1 to r5 are passable as written. r4 runs the whole CLI suite, which is where p1 bites if O1 is built alone.
- O1/O2 facts: I checked them against the gates (`test_cluster_c4.py`, `test_seaweedfs_iam_config.py`, `check_oauth2_proxy_guard.py`, `test_backup_coverage.py`).

## Findings

- p1: O1 is a `behaviour` with `needs: none`, but `test_every_nomad_job_has_containers` fails for any nomad_job without a box in the C4 PNGs. The `.drawio`/`.drawio.png` files are in no outcome's touches, and the C4 work sits in O2. `test_seaweedfs_iam_config.py` hard-codes `KEYLESS_JOBS` and is in no outcome's touches either. If O1 is built or split alone, the CLI gate fails. The touches need to put both with O1.

## Notes

Things to watch during the build. None of them breaks the plan:
- oauth2-proxy v7 sets `pass_basic_auth` to true by default. It strips the client's `Authorization` header and injects `Basic <sub>:`. OpenObserve is the first upstream behind these proxies with a login of its own, so if its UI calls fail after the second login, set `OAUTH2_PROXY_PASS_BASIC_AUTH=false` (and possibly `PASS_USER_HEADERS`).
- The existing oauth2-proxy copies run on radxa with loopback upstreams. OpenObserve runs on orangepi4a, so either put the proxy there or point it at 192.168.2.29.
- `scripts/check_oauth2_proxy_guard.py` has a hard-coded `JOBSPECS` tuple, so the new jobspec has to be added to it (already in touches).
- `mlflow-removal` is still `status: draft`, so it must be promoted before this ticket can start.
