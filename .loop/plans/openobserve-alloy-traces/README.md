---
type: plan
title: 'Plan: openobserve-alloy-traces'
description: Alloy exports in-cluster OTLP traces to OpenObserve as well as Tempo, with an ingest-only OpenObserve token it reads from Vault KV.
slug: openobserve-alloy-traces
depends_on: [mlflow-to-openobserve]
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:49:00+00:00'
---

# openobserve-alloy-traces

Relayed from: none

## Intent

Alloy (`deployments/infrastructure/services/alloy.hcl`, `nomad_job.alloy`
in `deployments/infrastructure/services.tf`) receives app traces on loopback
(127.0.0.1:4319 gRPC, 127.0.0.1:4320 HTTP) and its
`otelcol.processor.batch "default"` hands them only to
`otelcol.exporter.otlp "tempo"` at `192.168.2.47:4317`. This ticket adds a
second leg fed by the same batch processor: an `otelcol.exporter.otlphttp`
with `client { endpoint = "http://192.168.2.29:5080/api/default" }` (the
exporter appends `/v1/traces`) and `auth` from an `otelcol.auth.basic`
(spike:openobserve-alloy-traces/4). Tempo and its exporter stay as they are.
`tempo-to-openobserve` moves the other producers and the Grafana views, and
`tempo-removal` retires Tempo.

The outcome that shows it worked: a span posted to Alloy's loopback receiver
on any node shows up in OpenObserve's `default` traces stream and in Tempo.

1. **Alloy ingests with a named org ingestion token, not a user.** The
   open-source v1.2.0 build has one role, admin, so any Basic-auth user
   would be a full admin (spike:openobserve-alloy-traces/1). A named
   ingestion token (`o2oi_...`) may only ingest: it gets 401 on search, the
   users API, stream deletion and login. OpenObserve ignores the Basic
   username, so Alloy sends a fixed `alloy` with the token as the password
   (spike:openobserve-alloy-traces/3).
2. **The infrastructure root owns the KV path and the applications root
   fills it.** The infrastructure root applies first and must not block
   Alloy. It writes KV `default/alloy/openobserve` once in
   `deployments/infrastructure/secrets.tf`, holding a placeholder token, with
   `lifecycle { ignore_changes = [data_json] }`. The placeholder is a fixed,
   non-empty string that is not a token (for example `unset`). A non-empty
   value keeps Alloy away from any check that refuses an empty password,
   because a config Alloy refuses would stop log shipping on every node.
   OpenObserve answers 401 to it, and only the OpenObserve leg drops its
   batches (spike:openobserve-alloy-traces/4).
3. **The applications root mints the token.** A `terraform_data` in
   `deployments/applications/secrets.tf` (it writes Vault KV) runs a
   provisioner that uses OpenObserve's root login, which is admitted to 5080
   only over SSH on orangepi4a against `127.0.0.1:5080`. It lists
   `GET /api/default/ingestion-tokens`, POSTs `{"name":"alloy"}` only when
   no token has that name (a repeat name gets 400), reads the full value
   back from the list, and writes it into the existing path with
   `vault kv patch`. It adds no second `vault_kv_secret_v2` for the same
   path. The token value never lands in Terraform state, plan output,
   provisioner logs or a command line: it goes from the SSH call into
   `vault kv patch` through a pipe, and the root password does not appear on
   a command line either. It runs on every apply (a `timestamp()` trigger),
   which is safe because every rerun is idempotent: it finds the token and
   patches the same value. Running every time also covers a wiped
   `openobserve_data` volume, which deletes the token without changing the
   job, and a rebuilt OpenObserve. Before it lists tokens it waits for
   `127.0.0.1:5080/healthz` to answer 200, retrying for a bounded time like
   `null_resource.bifrost_ready`, so an apply that re-registers OpenObserve
   does not mint against an instance that is stopping or starting.
4. **Alloy reads the token from Vault with no policy change.** The shared
   `nomad-workloads` policy
   (`bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2`)
   lets a job read `secret/data/<namespace>/<job_id>/*`, so a bare
   `vault {}` on the alloy task reads `default/alloy/openobserve`. The KV
   path goes into `templatefile("services/alloy.hcl", ...)` so Terraform
   writes the path before it re-registers Alloy. A template renders the
   token into a file under `secrets/` (not `local/`, which `nomad alloc fs`
   can read), Alloy's config reads it with `local.file` and `is_secret =
   true` into `otelcol.auth.basic`, and the template has
   `change_mode = "restart"`, so Alloy
   picks up the real token once the applications root patches it. A KV key
   that is present but holds a placeholder renders as is. Only a missing
   path blocks a Nomad template.
5. **Rotation:** create a token under a new name (`alloy-2`), patch it into
   `default/alloy/openobserve`, wait until every Alloy has restarted, then
   PATCH the old token `{"enabled": false}`. OpenObserve has no rotate and
   no delete for ingestion tokens (spike:openobserve-alloy-traces/3), so the
   token name is a value the provisioner takes, not a literal in its script.
6. **No users-API mechanism here.** This ticket no longer creates an
   OpenObserve user. `tempo-to-openobserve` still needs its own `grafana`
   user, which must be admin because Grafana searches and a token cannot,
   so that plan keeps its own users-API step.
7. **The firewall opens to every node that runs Alloy.** Alloy runs on all
   five Nomad clients: firebat `192.168.2.30`, orangepi4a `192.168.2.29`,
   jetson `192.168.2.46`, ubuntu `192.168.2.47`, radxa `192.168.2.50`
   (`bootstrap/inventory/cluster.ini`, and the Loki rule that already lists
   all five). The `openobserve` entry in `local.firewall_rules` gains the four
   it lacks.
8. **Apply order.** Infrastructure first: it writes the placeholder and
   re-registers Alloy with the new exporter. The OpenObserve leg then times
   out or gets 401 and drops its batches, and the Tempo leg keeps delivering
   (spike:openobserve-alloy-traces/4). Then applications: the firewall
   first, then the token mint. Alloy restarts on the patched KV.

## Problems

- P1: In-cluster OTLP traces go only to Tempo, because Alloy's batch processor has one exporter, so OpenObserve sees no app spans
- P2: OpenObserve's only Basic-auth logins are admins, so anything that ships to it with a user login holds full admin rights
- P3: OpenObserve's port 5080 admits only firebat, so Alloy on the other four nodes cannot reach it

## Goals

- G1: Every span sent to Alloy's loopback receiver reaches OpenObserve as well as Tempo, with no producer change and nothing lost in Tempo
- G2: Alloy ingests into OpenObserve with an ingest-only credential it reads from Vault, never an admin login

## Outcomes

### O1: The infrastructure root writes KV `default/alloy/openobserve` once with a placeholder token it then ignores
- kind: support
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/secrets.tf`, `new:cli/tests/test_alloy.py`
- checked by: a test in `cli/tests/test_alloy.py` that the KV path holds a non-empty placeholder and ignores changes to `data_json`, and `scripts/tf_validate.sh`
- seen by: nobody

### O2: The applications root mints an OpenObserve ingestion token named `alloy` and patches it into that KV path
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `deployments/applications/secrets.tf`, `cli/tests/test_openobserve.py`
- checked by: a test in `cli/tests/test_openobserve.py` that the `terraform_data` runs on every apply, waits for `/healthz`, creates the token only when absent, patches KV with `vault kv patch`, has no output and keeps the token off the command line; a second apply that mints nothing; and an OTLP POST to `/api/default/v1/traces` with the KV token getting 200 while `_search` with it gets 401
- seen by: nobody

### O3: OpenObserve's firewall admits port 5080 from every node that runs Alloy
- kind: support
- goal: G1
- fixes: P3
- needs: none
- touches: `deployments/applications/services.tf`, `cli/tests/test_openobserve.py`
- checked by: a test in `cli/tests/test_openobserve.py` that the `openobserve` firewall entry admits 5080 from all five node addresses, and `sudo ufw status` on orangepi4a after the apply
- seen by: nobody

### O4: Alloy exports traces to OpenObserve beside Tempo from the same batch processor
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1, O2, O3
- touches: `deployments/infrastructure/services/alloy.hcl`, `deployments/infrastructure/services.tf`, `cli/tests/test_alloy.py`
- checked by: `uv run --directory cli pytest cli/tests/test_alloy.py` (the batch processor feeds both exporters, the Tempo exporter is unchanged, the OpenObserve exporter authenticates through `otelcol.auth.basic` with a token read from a `secrets/` file rendered from Vault, never a literal, and the template restarts Alloy on change), and a live span posted to 127.0.0.1:4320 on one node found in OpenObserve and in Tempo by its trace id
- seen by: operator

### O5: The knowledge bundle and docs show Alloy's second trace leg
- kind: support
- goal: G1
- fixes: P1
- needs: O4
- touches: `.okf/components/observability-pipeline.md`, `.okf/components/openobserve.md`, `.okf/architecture/deployment-layers.md`, `.okf/architecture/cluster-c4.md`, `.okf/architecture/cluster-c4/observability.drawio`, `.okf/architecture/cluster-c4/observability.drawio.png`, `docs/how-to/send-traces-to-openobserve.md`
- checked by: `kmctl check`, `uv run --directory cli pytest cli/tests/test_cluster_c4.py`, and `just pre_commit`
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve OSS v1.2.0 may offer no non-admin credential that can ingest OTLP traces. Real for users: the build has only the admin role, and `service_account` is stored as admin (spike:openobserve-alloy-traces/1). Settled by switching to a named org ingestion token, which ingests and gets 401 everywhere else, and which root can create and read back over the API (spike:openobserve-alloy-traces/3).
- R2: Alloy v1.19.2's `otelcol.exporter.otlphttp` with `otelcol.auth.basic` may not land spans at OpenObserve's `/api/default/v1/traces`. Settled by spike:openobserve-alloy-traces/4: `endpoint = ".../api/default"` and `traces_endpoint = ".../api/default/v1/traces"` both landed spans, and a 401 or a stopped OpenObserve dropped or retried only that leg while the Tempo-shaped leg kept delivering.
