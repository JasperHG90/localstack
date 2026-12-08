---
type: plan
title: 'Plan: mlflow-to-openobserve'
description: Deploy OpenObserve (open-source, keyless on SeaweedFS, behind oauth2-proxy) as the trace store that replaces MLflow; removal and feeds are separate stubs.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T11:49:43+00:00'
slug: mlflow-to-openobserve
epic: null
depends_on: [mlflow-removal]
priority: null
schema_version: '2.0'
---

# mlflow-to-openobserve

<!-- This template was registered in planning. To capture an idea as a stub
instead (intent for later, promoted by the operator), write the plan with
`status: draft` in its front matter before the ticket_register tool runs.
A hand-written plan's front matter needs type: plan, title, description and
slug; the ticket_register tool fills in generated. Optional: epic, depends_on,
priority, status, strictness and blocking. -->

Relayed from: none
<!-- When this ticket carries a finding raised while building another ticket,
replace "none" with that ticket's slug and the finding, in one line (ADR 0001). -->

## Intent

Put OpenObserve v1.2.0 (open-source AGPL build, image
openobserve/openobserve:v1.2.0, multi-arch) in MLflow's place as the store
for LLM and app traces. MLflow reserves 1536 MB on orangepi4a and boots at
about 730 MB before any job runs (spike:mlflow-oom/4), and it OOM-looped at
768 MB on 2026-12-03. OpenObserve runs as one Rust binary in local mode
(`ZO_LOCAL_MODE=true`, `ZO_LOCAL_MODE_STORAGE=s3`) with a small host volume
for `ZO_DATA_DIR` (SQLite metadata and WAL) and its data in a SeaweedFS
bucket. The number to record at build time: OpenObserve's reservation and
measured resident memory beside MLflow's 1536 MB. It runs on orangepi4a in
the slot MLflow leaves: the operator chose to remove MLflow first
(`mlflow-removal`, which this ticket depends on) because firebat has no CPU
to spare and ubuntu has 136 MB unallocated until Tempo goes.

plan.split split the operator's ask into this ticket and four stubs:
`mlflow-removal` (remove MLflow and drop its data, which runs first and frees
the slot), and three that need this ticket's OpenObserve: `openobserve-alloy-traces` (Alloy exports in-cluster traces
to OpenObserve as well as Tempo), `bifrost-genai-traces` (Bifrost's OTel
plugin sends gen_ai spans through Alloy, after the Alloy stub) and
`openobserve-ci-ingest` (HAProxy verifies a CI caller's Vault identity token
and adds the ingest header). Tempo, Loki, Prometheus and Grafana stay as
they are; retiring Tempo is ticket `tempo-to-openobserve`.

What changes:

- OpenObserve runs as `new:deployments/applications/services/openobserve.hcl`,
  keyless on SeaweedFS (ADR 0017): `AWS_WEB_IDENTITY_TOKEN_FILE`,
  `AWS_ROLE_ARN`, `AWS_ROLE_SESSION_NAME` and an HTTPS
  `AWS_ENDPOINT_URL_STS` at the `s3.lab` edge route
  (`docs/reference/edge-routes.md`), because object_store 0.14.2 refuses a
  plain-http STS call. `ZO_S3_ACCESS_KEY` and `ZO_S3_SECRET_KEY` stay empty.
  `ZO_COMPACT_DATA_RETENTION_DAYS` is set (its default is 3650 days). The
  root password, which needs upper, lower, digit and special characters, is
  a `random_password` in Vault KV.
- The UI sits behind its own oauth2-proxy copy,
  `new:deployments/infrastructure/services/oauth2-proxy-openobserve.hcl`,
  following `deployments/infrastructure/services/oauth2-proxy-registry-ui.hcl`,
  with Vault sign-in through the `lab` provider and OpenObserve's own login
  behind it (two logins, accepted by the operator). That satisfies ADR 0009.
  The existing proxies run on radxa and reach their upstreams on loopback;
  OpenObserve is on orangepi4a, so this proxy reaches it at its LAN address
  (or runs on orangepi4a). oauth2-proxy replaces the browser's
  `Authorization` header by default, which would break OpenObserve's own
  login, so `OAUTH2_PROXY_PASS_BASIC_AUTH=false`. The C4 diagrams gain both
  jobs in O1, because `cli/tests/test_cluster_c4.py` fails for a job with no
  box, and `cli/tests/test_seaweedfs_iam_config.py` lists the new keyless
  job.
  `scripts/check_oauth2_proxy_guard.py` covers the new jobspec. The dash
  gets an OpenObserve tile in
  `deployments/applications/services/dash/tiles.json`.
- The decision record that retires MLflow for OpenObserve and supersedes
  ADR 0037, 0038 and 0040 is written by `mlflow-removal`; this ticket adds a
  correction or follow-up only if the deployment departs from it.
  A component page, a how-to, the C4 diagrams and the placement pages
  describe OpenObserve.

The outcome that shows it worked: after a Vault sign-in and OpenObserve's
own login, the operator sees an OTLP span posted to OpenObserve in its UI,
and OpenObserve's data objects are in its SeaweedFS bucket with no static S3
key anywhere in its job.

## Problems

- P1: MLflow is too slow and heavy for a trace store on small nodes: 1536 MB reserved on orangepi4a, about 730 MB at boot, and an OOM loop on 2026-12-03
- P2: Nothing in the knowledge bundle, the docs or the C4 diagrams describes OpenObserve

## Goals

- G1: Traces land in a fast, light store fit for edge nodes, readable only after a Vault sign-in
- G2: The docs and knowledge describe the trace store as it runs

## Outcomes

### O1: OpenObserve runs keyless on SeaweedFS behind oauth2-proxy and Vault sign-in
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/services/openobserve.hcl`, `new:deployments/infrastructure/services/oauth2-proxy-openobserve.hcl`, `deployments/applications/services.tf`, `deployments/applications/storage.tf`, `deployments/applications/secrets.tf`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/services/haproxy.hcl`, `deployments/infrastructure/services/backup-s3.hcl`, `deployments/applications/services/dash/tiles.json`, `applications/dash/backend/tests/test_tiles.py`, `scripts/check_oauth2_proxy_guard.py`, `new:cli/tests/test_openobserve.py`, `cli/tests/api/test_haproxy.py`, `cli/tests/fixtures/haproxy_cfg.py`, `cli/tests/test_seaweedfs_iam_config.py`, `.okf/architecture/cluster-c4.md`, `.okf/architecture/cluster-c4/observability.drawio`, `.okf/architecture/cluster-c4/observability.drawio.png`, `.okf/architecture/cluster-c4/edge.drawio`, `.okf/architecture/cluster-c4/edge.drawio.png`, `cli/tests/test_cluster_c4.py`
- checked by: `new:cli/tests/test_openobserve.py` (no static S3 key, retention set, HTTPS STS endpoint, host volume and placement match), the oauth2-proxy guard, an unauthenticated request to the UI host redirected to Vault, and an OTLP span posted to OpenObserve showing in its UI
- seen by: operator

### O2: okf pages and a how-to describe OpenObserve
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `new:.okf/components/openobserve.md`, `.okf/components/observability-pipeline.md`, `.okf/nodes/placement.md`, `.okf/nodes/orangepi4a.md`, `.okf/summary.md`, `new:docs/how-to/send-traces-to-openobserve.md`, `docs/reference/edge-routes.md`
- checked by: `kmctl check`, `cli/tests/test_how_to_skeleton.py` and `just pre_commit`
- seen by: operator

## Could invalidate this plan

- Keyless storage may not work: OpenObserve v1.2.0 (object_store 0.14.2, `AmazonS3Builder::from_env()`) may fail to exchange a Nomad workload identity token at SeaweedFS 4.48's STS through the HTTPS `s3.lab` edge route, or fail to read and write the bucket with the temporary credentials. If so, OpenObserve needs a static S3 key, which ADR 0017 rules out for new jobs. Settled by spike:mlflow-to-openobserve/3: object_store 0.14.2's from_env WebIdentity flow got credentials from SeaweedFS 4.48 STS at https://s3.lab.orangecluster.nl and signed reads that the role's policy allowed and denied as written. OpenObserve only sets static keys when `ZO_S3_ACCESS_KEY`/`ZO_S3_SECRET_KEY` are non-empty (`src/infra/src/storage/remote.rs:285-290` at v1.2.0), so empty keys fall through to web identity. Writes and LIST rest on the job's own role policy, built like Tempo's.
- The open-source build may have no LLM view: OpenObserve v1.2.0 AGPL may not show an OTLP span carrying gen_ai attributes in an LLM view, which removes the reason to pick OpenObserve over MLflow for LLM traces. Settled by spike:mlflow-to-openobserve/1: the opensource build serves LLM Insights (latency, tokens, cost) and Sessions with no enterprise gate, grouping sessions by `gen_ai_conversation_id`; evals, prompts and playground are enterprise-only.
- orangepi4a may lack room even after MLflow leaves: OpenObserve plus a host volume for `ZO_DATA_DIR` may not fit in the memory MLflow frees there (third-party figures say 512 MB at least, 1 to 2 GB advised), leaving no node for it while Tempo still holds ubuntu and firebat has no CPU to spare. Settled by spike:mlflow-to-openobserve/2: with MLflow's 1536 MB and 1000 MHz back, orangepi4a has 2024 MB and 9128 MHz unallocated; a 1024 MB / 500 MHz reservation leaves 1000 MB, against a measured peak of 475 MiB.
