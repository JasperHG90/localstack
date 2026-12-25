---
type: verdict
title: 'Verdict: mlflow-to-openobserve reviewer round 1'
description: 'reviewer verdict for round 1 of mlflow-to-openobserve: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-08T18:58:28+00:00'
slug: mlflow-to-openobserve
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change is sound and can be committed once two small doc fixes land. OpenObserve runs keyless with no S3 key in its job. Its role trusts only its own job. The root password comes from a random_password in Vault. HAProxy sends the UI host to a new oauth2-proxy on orangepi4a and never to 5080. The direct-to-8333 data path with an HTTPS STS endpoint matches OpenObserve's and object_store's code. I found one false claim in the new how-to (the age limit for spans) and one grammar slip. Neither needs a second review.

## Checked

- **Gates.** I re-ran gate_stamp on the worktree. It came back green at fingerprint 689a2b769b3c…: pre_commit, cli_tests, r1 (19 passed), r2 (14), r3 (4) and r4 (29, which includes kmctl check and the dash tile tests) all passed.
- **r1 test strength.** I read every test in cli/tests/test_openobserve.py. Each one asserts its fails_when clause: the image list equals the v1.2.0 tag, the first constraint is orangepi4a, retention is set and below 3650, the four static key names appear in neither the jobspec nor the nomad_job call, the STS endpoint starts with https, ZO_DATA_DIR matches the volume_mount, and that volume's host volume is constrained to orangepi4a. The trust test renders local.seaweedfs_iam through the real fixture and asserts the exact Condition map.
- **r2.** openobserve.hcl is in the guard script's JOBSPECS. The HAProxy test parses haproxy.hcl. It checks that the route's port equals the proxy's listen port and is not 5080, and that the host is 192.168.2.29. PASS_BASIC_AUTH=false is asserted.
- **r3.** The template lines must match `{{ with secret "${root_secret}" }}` exactly. ZO_ROOT_USER_PASSWORD appears in exactly one .tf/.hcl file under deployments/. random_password pins every character class, and its override_special is `-_`.
- **ZO_S3_SERVER_URL direct, STS over HTTPS.** I fetched OpenObserve v1.2.0 remote.rs. init_aws_config calls `AmazonS3Builder::from_env()` with ClientOptions `.with_allow_http(true)`, sets the endpoint from ZO_S3_SERVER_URL, and sets keys only when they are non-empty. object_store's web-identity provider builds its own HTTPS-only client, so `https://s3.lab` for STS and `http://…:8333` for data both work. HAProxy's `s3` backend is the same weed server at 192.168.2.29:8333. The temporary credentials are issued and checked by one process, so they are valid on the direct port. SeaweedFS and OpenObserve share orangepi4a, so the dial to the node's own LAN address goes over local routing. The seaweedfs firewall entry admits 192.168.0.0/16 to 8333 anyway. The runtime image is debian trixie-slim with ca-certificates (deploy/build/Dockerfile.aarch64), so the HTTPS STS call has roots to verify against. orangepi4a already resolves lab names, because SeaweedFS there verifies the nomad.lab issuer.
- **Memory.** OpenObserve sizes its memory cache and its datafusion pool from `sysinfo::get_memory_limit()`, which reads the cgroup (config.rs check_memory_config, utils/sysinfo). The component page's claim is correct, and the 1024 MB limit is what it plans against: 256 MB of cache and about 384 MB of datafusion.
- **ADR 0017.** openobserve was added to seaweedfs_keyless_jobs. Its role trusts the `nomad` provider with StringEquals nomad_job_id=openobserve and StringLike sub `global:default:openobserve:*`, and its policy reaches only the `openobserve` bucket. The bucket has empty writers and readers, so no static key user exists. **ADR 0009.** No route reaches 5080 except loopback from the proxy and port 5080 from .30. The 5081 gRPC port is outside every ufw rule, and the Ansible base ports are SSH, HashiStack and 20000:32000.
- **Apply order.** The infrastructure root carries the role (re-rendering seaweedfs.hcl, so SeaweedFS restarts), the host volume, the proxy, the OIDC redirect URI, the HAProxy route (HAProxy re-renders too) and the 4183 rule. The applications root then makes the bucket, the KV secret, the job (which depends on aws_s3_bucket.seaweedfs and implicitly on the KV through `.path`) and the 5080 rule. The component page and services.tf comments both say to apply infrastructure first, and the component page says SeaweedFS restarts.
- **Builder's choices.** Putting the proxy on orangepi4a with a loopback upstream is backed by radxa's recorded 598 MB free. Reusing the shared client with an added redirect URI follows the registry-ui precedent, and it gets its own KV copies under its job prefix. The bucket stays non-durable with 30d retention, the same as Loki (30d) and Tempo (720h). Both firewall rules admit .30 only. ZO_DISK_CACHE_MAX_SIZE is 4096, which avoids OpenObserve's default of half the free disk. ZO_TELEMETRY=false. I judge all of these sound.
- **Docs and okf.** I read openobserve.md, edge-proxy, observability-pipeline, seaweedfs, orangepi4a, placement, firebat, terraform-roots, deployment-layers (the "fifteen host volumes" count matches 15 resources), host-firewall, workload-identity-chain, summary, edge-routes, vault-human-auth and vault-login-mfa, and looked at both C4 PNGs. They match the code. The spike figures (342/475 MiB from spike 1, 2024 MB / 9128 MHz from spike 2) match the spike READMEs.
- **How-to skeleton.** The page has the title, four H2s in order and Steps 1 to 5. The skeleton test is in the green CLI suite. The developer policy reads secret/data/default/*, so Step 1's `vault kv get` works for the prerequisite groups.
- **MLflow correction.** `default/mlflow/postgres` existed in history (git log -S finds e0753516b, the early MLflow with Postgres). The removed Terraform wrote only five paths, so a sixth leftover path is plausible. ADR 0043 is still `status: draft`, so editing it in place is allowed. I cannot verify the purge date itself, which is an operator fact.
- **Client data.** I grepped the diff for ticket-id patterns and email addresses outside orangecluster.nl and found none.
- **r5 (judgment, not yet applied).** The change should satisfy it. The apply must check:
  1. Infrastructure first. Expect a brief S3 outage for loki, tempo and registry while SeaweedFS restarts, and an edge blip while HAProxy restarts.
  2. `curl -sI https://openobserve.lab.orangecluster.nl` returns a 302 to Vault.
  3. The OpenObserve alloc logs show the STS exchange succeeding, with no 403 or TLS error.
  4. A span with gen_ai attributes and a timestamp within 5 hours shows under Traces and LLM Insights after both logins.
  5. Objects appear in the `openobserve` bucket once the WAL flushes, which takes minutes, not seconds.
  6. Credentials still refresh after the 1h token TTL.
  7. `ufw status` on orangepi4a admits only .30 to 5080 and 4183, and nothing to 5081.
  8. Memory stays under 1024 MB for 24h, and the measured RSS replaces "not recorded yet" in openobserve.md and orangepi4a.md beside MLflow's 1536 MB.

## Findings

- **f1** (docs, not blocking): Step 3 of docs/how-to/send-traces-to-openobserve.md says spans older than 30 days are rejected because of retention. The real limit is ZO_INGEST_ALLOWED_UPTO, 5 hours by default (src/core/src/traces/mod.rs:824 and :1028 at v1.2.0). A reader replaying a span from yesterday would hit `rejectedSpans` and blame the wrong cause. Change the text to "within the last 5 hours (ZO_INGEST_ALLOWED_UPTO)". The command already uses the clock.
- **f2** (nit, not blocking): docs/reference/vault-human-auth.md:116 reads "every oauth2-proxy job asks only for openid and admit". It should say "admits".

## Notes

During this stamp, the harness's state commit in the primary checkout ran kmctl-check, which rewrote `.okf/proposals/index.md` and then reverted it because of unstaged changes. That index drift is in the primary checkout and is not part of this ticket's tree.
