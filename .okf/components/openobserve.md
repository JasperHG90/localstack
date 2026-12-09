---
type: component
title: OpenObserve, the trace store
description: "How OpenObserve Enterprise v1.2.0 runs on orangepi4a in the slot MLflow left: one process in local mode, roles checked against OpenFGA on loopback, data keyless in the openobserve SeaweedFS bucket, metadata on a host volume, its UI behind its own oauth2-proxy and its own login, a root user from Vault, and the ingest-only token Alloy sends traces with. Lists the resources in each root, the firewall callers, how to rotate the token, and the settings that fail quietly."
tags: [openobserve, tracing, observability, seaweedfs, keyless, oauth2-proxy, orangepi4a, openfga, enterprise]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-12-08
stale_after: 2027-01-08
sources:
  - id: openobserve-jobspec
    resource: deployments/applications/services/openobserve.hcl
  - id: openfga-jobspec
    resource: deployments/applications/services/openfga.hcl
  - id: openfga-test
    resource: cli/tests/test_openfga.py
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
  - id: alloy-jobspec
    resource: deployments/infrastructure/services/alloy.hcl
  - id: mint-script
    resource: scripts/openobserve_mint_ingest_token.sh
  - id: alloy-test
    resource: cli/tests/test_alloy.py
  - id: push-dashboards
    resource: scripts/openobserve_push_dashboards.sh
  - id: dashboards
    resource: deployments/applications/openobserve/dashboards/openviking-traces.json
  - id: dashboards-test
    resource: cli/tests/test_openobserve_dashboards.py
---

# OpenObserve, the trace store

OpenObserve v1.2.0, the Enterprise build, is the cluster's store for LLM and
app traces. Enterprise is free under 50 GB of ingest a day, under a
proprietary EULA that requires telemetry
([ADR 0045](/decisions/0045-run-openobserve-enterprise-under-its-free-tier-eula-with-telemetry-on.md)).
It runs with no license key. It took the orangepi4a slot MLflow left
([ADR 0043](/decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md),
[MLflow](/components/mlflow.md)). It runs next to Tempo until `tempo-removal`:
every producer sends to Alloy, and Alloy sends every span to both
([the observability pipeline](/components/observability-pipeline.md)).

It serves LLM Insights (latency, tokens, cost) and Sessions for spans with
`gen_ai_*` attributes (spike:mlflow-to-openobserve/1).

## Roles

Enterprise checks every role against an OpenFGA server. With
`O2_OPENFGA_ENABLED` set and none answering, OpenObserve panics at start
(spike:openobserve-enterprise/2), so `nomad_job.openobserve` depends on
`nomad_job.openfga`, which waits for its health check (`detach = false`).
OpenFGA runs on the same node with host networking and binds HTTP (8080),
gRPC (8081) and metrics (2112) to `127.0.0.1`, with the playground off. Only
OpenObserve reaches it, so it has no key and no firewall rule. A prestart
task runs `openfga migrate` against its Postgres database.

OpenObserve writes one store, `openobserve`, and its model on first start,
then reuses both across restarts of either side, and role bindings hold
(spike:openobserve-enterprise/6). It finds the model through `/ofga/model` in
its own metadata, so losing `openobserve_data` while Postgres keeps the store
is untested.

The built-in `viewer` role can search traces and gets 403 on deleting a
stream, creating a user and editing a role. Root and the ingestion token kept
working across the swap from the open-source build
(spike:openobserve-enterprise/8).

## What runs where

| Piece | Root | Where | Port |
|---|---|---|---|
| `nomad_job.openobserve` | applications | orangepi4a, literal constraint | 5080 UI and OTLP/HTTP, 5081 gRPC (declared, nothing uses it) |
| `nomad_job.openfga` | applications | orangepi4a, literal constraint | 8080 HTTP, 8081 gRPC, 2112 metrics, all on `127.0.0.1` |
| Postgres database and role `openfga`, KV `default/openfga/postgres` | applications | firebat, Vault | |
| `nomad_job.oauth2_proxy_openobserve` | infrastructure | orangepi4a | 4183 |
| `nomad_dynamic_host_volume.openobserve_data` | infrastructure | orangepi4a | mounted at `/data`, `ZO_DATA_DIR` |
| role `openobserve` in `local.seaweedfs_keyless_jobs` | infrastructure | SeaweedFS IAM config | |
| bucket `openobserve` in `local.buckets` | applications | SeaweedFS | |
| `random_password.openobserve_root`, KV `default/openobserve/root` | applications | Vault | |
| KV `default/alloy/openobserve`, placeholder token | infrastructure | Vault | |
| `terraform_data.openobserve_alloy_token`, mints and patches that token | applications | runs `scripts/openobserve_mint_ingest_token.sh` on every apply | |
| HAProxy `openobserve.lab.orangecluster.nl` to `192.168.2.29:4183` | infrastructure | firebat | 443 |

Apply the infrastructure root first: it holds the role, the host volume and
the proxy. Adding the role re-renders SeaweedFS's IAM file, and SeaweedFS reads
that file only at start, so that apply restarts SeaweedFS
([SeaweedFS](/components/seaweedfs.md)).

## Memory

The job reserves 1024 MB and 500 MHz. MLflow reserved 1536 MB and 1000 MHz in
the same slot and booted at about 730 MB. OpenObserve measured 342 MiB idle
and 475 MiB after LLM queries on a near-empty local instance
(spike:mlflow-to-openobserve/1). Measured on orangepi4a on 2026-12-09,
minutes after the Enterprise build started, with traces only: OpenObserve
used 324 MiB and OpenFGA 44 MiB (Nomad allocation stats).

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

## Alloy's ingestion token

Alloy on every node exports traces to `http://192.168.2.29:5080/api/default`
with Basic auth: username `alloy`, which OpenObserve ignores, and an org
ingestion token as the password. It uses a token rather than a user because
the open-source build it was built on had one role, admin
(spike:openobserve-alloy-traces/1). A named ingestion token (`o2oi_...`) may
only ingest: it gets 401 on search, the users API, stream deletion and login
(spike:openobserve-alloy-traces/3).

The token crosses both roots:

1. The infrastructure root writes KV `default/alloy/openobserve` with
   `token = "unset"` and `ignore_changes = [data_json]`, and passes the path
   into Alloy's jobspec. Alloy renders the token into `secrets/openobserve_token`
   and reads it with `local.file` (`is_secret = true`). Until the token is
   minted OpenObserve answers 401 and only Alloy's OpenObserve leg drops its
   batches. Tempo and Loki keep receiving.
2. The applications root's `terraform_data.openobserve_alloy_token` runs
   `scripts/openobserve_mint_ingest_token.sh` on every apply. It opens an SSH
   tunnel to `127.0.0.1:5080` on orangepi4a, waits up to two minutes for
   `/healthz`, lists `GET /api/default/ingestion-tokens`, POSTs
   `{"name":"alloy"}` only if no token has that name, and pipes the value into
   `vault kv patch ... token=-`. The root login reaches curl as a config on
   stdin. Neither secret is on a command line, in an output or in the
   applications state.
3. Alloy's template has `change_mode = "restart"`. Nomad re-reads the KV path
   about every five minutes, so Alloy restarts with the real token within
   that time of the applications apply.

Running on every apply covers a wiped `openobserve_data` volume, which deletes
the token without changing anything Terraform sees. `nomad_job.openobserve`
sets `detach = false`, so the mint does not reach the old allocation while it
stops.

`vault_kv_secret_v2.alloy_openobserve` sets `disable_read = true`, so the
infrastructure root's refresh never copies the patched token into its state.
`ignore_changes` alone would stop the write-back but not that read.

The cost: Alloy now has a `vault {}` block, so an Alloy allocation cannot
start while Vault is sealed or down, and that node's logs stop reaching Loki
until it can. After a power cut, unseal Vault (`just unseal_vault`) before
expecting logs. Before this, log shipping did not depend on Vault.

### Rotating the token

OpenObserve has no rotate and no delete for ingestion tokens (DELETE gets
405), so a rotation is a new name:

1. Change `"alloy"` to a new name, such as `"alloy-2"`, in
   `terraform_data.openobserve_alloy_token` and apply the applications root.
   It creates the new token and patches it into KV.
2. Wait until every Alloy has restarted: `nomad alloc status` for each Alloy
   allocation shows a restart after the patch, and Alloy's logs show no 401.
3. Disable the old token from orangepi4a, with the root login on stdin:

   ```bash
   printf 'user = "root@lab.orangecluster.nl:%s"\n' \
     "$(vault kv get -mount=secret -field=password default/openobserve/root)" |
     ssh orangepi@192.168.2.29 curl -K - -fsS -X PATCH \
       -H "Content-Type:application/json" --data '{\"enabled\":false}' \
       http://127.0.0.1:5080/api/default/ingestion-tokens/alloy
   ```

## Firewall

`openobserve` in the applications root admits all five node addresses to
5080, because Alloy runs on every node and exports from each. A node missing
from the list drops its spans with no error, and
`cli/tests/test_openobserve.py` fails if one goes missing. `192.168.2.30` is
also HAProxy's node, where `openobserve-ci-ingest` will route CI ingest, and
`192.168.2.47` is also Prometheus's node, which scrapes `/metrics` there. The proxy dials
OpenObserve on loopback, which ufw does not filter. `oauth2_proxy_openobserve`
in the infrastructure root admits `192.168.2.30` to 4183.

## Dashboards

Trace dashboards are JSON files in
`deployments/applications/openobserve/dashboards/`, one OpenObserve v8
dashboard each. `terraform_data.openobserve_dashboards` in the applications
`services.tf` runs `scripts/openobserve_push_dashboards.sh` on every apply,
because OpenObserve keeps dashboards in its own database: a UI edit or a wiped
volume changes nothing Terraform can see. The script opens the same tunnel and
root login as the mint script, puts every file in the folder `lab`, and finds
each dashboard by exact title, since POST mints its own id and titles need not
be unique (spike:tempo-to-openobserve/4). It creates a missing dashboard,
leaves alone one whose stored values match every value the file sets, and
otherwise PUTs with the current `hash`. Every PUT changes the hash, so it does
not PUT an unchanged one. Two dashboards with one title stop the apply.
A UI edit lasts until the next apply.

`OpenViking traces` rebuilds Tempo's five TraceQL panels in SQL on the
`default` traces stream. Dotted span attributes become underscored columns,
and integer attributes arrive as strings, so the averages `CAST` them
(spike:tempo-to-openobserve/1). `duration` is in microseconds.

## Disk

`ZO_DISK_CACHE_MAX_SIZE` is 4096 MB. Unset, OpenObserve lets its disk cache
take half the free space of the volume, up to 500 GB, and the mkdir plugin's
`capacity_max` does not limit a directory on `/`, the disk SeaweedFS stores
every bucket on.

## Tests

`cli/tests/test_openobserve.py` pins the Enterprise image by digest alone,
telemetry on, OpenFGA on loopback, the node, local mode, the
retention, the absence of any static key, the HTTPS STS endpoint, the host
volume's node, the role's trust and the root password's path through Vault.
It also pins the firewall's five callers and runs the mint script against
stand-ins for `vault`, `ssh` and `curl`: the token is created only when
absent, the health wait gives up, and no secret reaches a command line.
`cli/tests/test_openfga.py` pins OpenFGA's loopback listeners, the playground
off, the Postgres datastore from Vault, the prestart migrate and the order
of the two jobs.
`cli/tests/test_openobserve_dashboards.py` pins the five panels' SQL, the push
on every apply, and runs the push script against a fake API: create, leave
alone, replace with the current hash, and refuse a duplicate title.
`cli/tests/test_alloy.py` pins the KV placeholder, the `secrets/` file, the
restart on change and the unchanged Tempo exporter.
`cli/tests/api/test_haproxy.py` checks that the edge sends the UI host to the
proxy, never to 5080.

Related: [the HAProxy edge](/components/edge-proxy.md),
[SeaweedFS](/components/seaweedfs.md),
[orangepi4a](/nodes/orangepi4a.md).
