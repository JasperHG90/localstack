---
type: component
title: OpenObserve, the trace store
description: "How OpenObserve v1.2.0 runs on orangepi4a in the slot MLflow left: one process in local mode, data keyless in the openobserve SeaweedFS bucket, metadata on a host volume, its UI behind its own oauth2-proxy and its own login, and a root user from Vault. Lists the resources in each root, the firewall callers, and the settings that fail quietly."
tags: [openobserve, tracing, observability, seaweedfs, keyless, oauth2-proxy, orangepi4a]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-12-08
stale_after: 2027-01-08
sources:
  - id: openobserve-jobspec
    resource: deployments/applications/services/openobserve.hcl
  - id: proxy-jobspec
    resource: deployments/infrastructure/services/oauth2-proxy-openobserve.hcl
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: app-storage
    resource: deployments/applications/storage.tf
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: infra-oidc
    resource: deployments/infrastructure/oidc.tf
  - id: infra-secrets
    resource: deployments/infrastructure/secrets.tf
  - id: haproxy
    resource: deployments/infrastructure/services/haproxy.hcl
  - id: test
    resource: cli/tests/test_openobserve.py
---

# OpenObserve, the trace store

OpenObserve v1.2.0, the open-source AGPL build, is the cluster's store for LLM
and app traces. It took the orangepi4a slot MLflow left
([ADR 0043](/decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md),
[MLflow](/components/mlflow.md)). It runs next to Tempo for now: nothing ships
traces to it yet, and Tempo stays the target of Alloy and OpenViking until
the later tickets move them ([the observability pipeline](/components/observability-pipeline.md)).

The open-source build serves LLM Insights (latency, tokens, cost) and
Sessions for spans with `gen_ai_*` attributes, with no enterprise gate.
Evals, prompts and the playground are enterprise-only
(spike:mlflow-to-openobserve/1).

## What runs where

| Piece | Root | Where | Port |
|---|---|---|---|
| `nomad_job.openobserve` | applications | orangepi4a, literal constraint | 5080 UI and OTLP/HTTP, 5081 gRPC (declared, nothing uses it) |
| `nomad_job.oauth2_proxy_openobserve` | infrastructure | orangepi4a | 4183 |
| `nomad_dynamic_host_volume.openobserve_data` | infrastructure | orangepi4a | mounted at `/data`, `ZO_DATA_DIR` |
| role `openobserve` in `local.seaweedfs_keyless_jobs` | infrastructure | SeaweedFS IAM config | |
| bucket `openobserve` in `local.buckets` | applications | SeaweedFS | |
| `random_password.openobserve_root`, KV `default/openobserve/root` | applications | Vault | |
| HAProxy `openobserve.lab.orangecluster.nl` to `192.168.2.29:4183` | infrastructure | firebat | 443 |

Apply the infrastructure root first: it holds the role, the host volume and
the proxy. Adding the role re-renders SeaweedFS's IAM file, and SeaweedFS reads
that file only at start, so that apply restarts SeaweedFS
([SeaweedFS](/components/seaweedfs.md)).

## Memory

The job reserves 1024 MB and 500 MHz. MLflow reserved 1536 MB and 1000 MHz in
the same slot and booted at about 730 MB. OpenObserve measured 342 MiB idle
and 475 MiB after LLM queries on a near-empty local instance
(spike:mlflow-to-openobserve/1). Measured resident memory on orangepi4a:
not recorded yet. It is taken after the first apply and goes here.

OpenObserve sizes its query memory pool and memtable from the cgroup limit,
so the reservation is also what it plans against.

## Keyless storage

OpenObserve builds its S3 client with object_store's
`AmazonS3Builder::from_env()` and sets static keys only when
`ZO_S3_ACCESS_KEY` and `ZO_S3_SECRET_KEY` are non-empty
(`src/infra/src/storage/remote.rs` at v1.2.0). The job sets neither, so the
client reads `AWS_WEB_IDENTITY_TOKEN_FILE`, `AWS_ROLE_ARN` and
`AWS_ENDPOINT_URL_STS` and trades the Nomad workload identity JWT (audience
`seaweedfs`) at SeaweedFS's STS. The role trusts only this job's
`nomad_job_id` and `sub`
([ADR 0017](/decisions/0017-seaweedfs-keyless-roles-bound-per-job.md)).

Two settings fail quietly or loudly if changed:

- `AWS_ENDPOINT_URL_STS` must be HTTPS. object_store forces HTTPS for STS, so
  the exchange goes through the `s3.lab` edge route rather than to port 8333.
  Data does not: `ZO_S3_SERVER_URL` is SeaweedFS's own address on port 8333
  over plain http, which object_store allows for S3, so trace traffic never
  crosses HAProxy on firebat, which has no CPU to spare.
- `ZO_S3_FEATURE_FORCE_HOSTED_STYLE` stays false: SeaweedFS serves
  path-style buckets.

The bucket is not in `seaweedfs_durable_buckets`, so `backup-s3` does not
copy it. Traces are kept 30 days (`ZO_COMPACT_DATA_RETENTION_DAYS`), the same
as Loki and Tempo, whose buckets are also left out. Losing orangepi4a loses
them.

## Sign-in

A browser passes two logins. The proxy signs the person in through Vault's
`lab` provider, using the `oauth2-proxy` OIDC client that dash and registry-ui
already share, with this proxy's redirect URI added to it. OpenObserve then
asks for its own login. `OAUTH2_PROXY_PASS_BASIC_AUTH=false` keeps the proxy
from replacing the browser's `Authorization` header, which would break that
second login. `scripts/check_oauth2_proxy_guard.py` refuses a skip-auth key in
the proxy's jobspec.

The root user comes from `default/openobserve/root`, rendered into the job by
a Vault template. OpenObserve creates it on the first start only: rotating the
secret later does nothing until the password is also changed inside
OpenObserve. The password is 32 characters with each class OpenObserve
requires, and its symbols are limited to `-` and `_` so an env file and a
basic-auth header pass it unchanged.

## Firewall

`openobserve` in the applications root admits `192.168.2.30` to 5080:
HAProxy's node, where `openobserve-ci-ingest` will route CI ingest, and where
the operator can post a span through an SSH tunnel
(`docs/how-to/send-traces-to-openobserve.md`). The proxy dials OpenObserve on
loopback, which ufw does not filter. `oauth2_proxy_openobserve` in the
infrastructure root admits `192.168.2.30` to 4183.

Not opened yet, for the tickets that need them: each node's Alloy
(`openobserve-alloy-traces`) and Grafana on `192.168.2.47`
(`tempo-to-openobserve`).

## Disk

`ZO_DISK_CACHE_MAX_SIZE` is 4096 MB. Unset, OpenObserve lets its disk cache
take half the free space of the volume, up to 500 GB, and the mkdir plugin's
`capacity_max` does not limit a directory on `/`, the disk SeaweedFS stores
every bucket on.

## Tests

`cli/tests/test_openobserve.py` pins the image, the node, local mode, the
retention, the absence of any static key, the HTTPS STS endpoint, the host
volume's node, the role's trust and the root password's path through Vault.
`cli/tests/api/test_haproxy.py` checks that the edge sends the UI host to the
proxy, never to 5080.

Related: [the HAProxy edge](/components/edge-proxy.md),
[SeaweedFS](/components/seaweedfs.md),
[orangepi4a](/nodes/orangepi4a.md).
