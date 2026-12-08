---
type: component
title: MLflow, removed
description: "Deprecated and removed. MLflow 3 kept LLM traces on orangepi4a behind Vault sign-in until mlflow-removal (ADR 0043) deleted it from both Terraform roots and dropped its databases, bucket, KV paths, OIDC client and CI roles, to free its 1536 MB for OpenObserve. Kept as the history of how it was wired and what it cost."
tags: [mlflow, tracing, llm, oidc, vault, orangepi4a, history]
status: deprecated
generated:
  by: claude-opus/5.5
  at: 2026-11-30
sources:
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: app-database
    resource: deployments/applications/database.tf
  - id: app-storage
    resource: deployments/applications/storage.tf
  - id: infra-oidc
    resource: deployments/infrastructure/oidc.tf
  - id: infra-machine-roles
    resource: deployments/infrastructure/machine_roles.tf
  - id: infra-variables
    resource: deployments/infrastructure/variables.tf
---

# MLflow, removed

**Deprecated and removed**
([ADR 0043](/decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md)).
MLflow 3.18.0 served `https://mlflow.lab.orangecluster.nl` from orangepi4a
from 2026-11-30. Apps sent it LLM traces with the MLflow SDK, and kmctl's
knowledge audit sent its CI traces. It was too slow and too heavy for what it
gave: it reserved 1536 MB, booted at about 730 MB before any job ran, and
needed our own image with a patched community plugin. The operator chose
OpenObserve as the trace store, and removed MLflow first so OpenObserve can
take its slot on orangepi4a (`mlflow-to-openobserve`).

**What remains.** Nothing on the cluster once both roots are applied and
two manual steps have run. The applies destroy the `mlflow` and
`mlflow_auth` databases and their role, the `mlflow` bucket and its writer,
the `mlflow` Bifrost key, the OIDC client, the `mlflow-terraform` role,
policy and group, and each `ci-mlflow-<key>` role and policy. Two things a
destroy does not undo:

- A destroyed `vault_kv_secret_v2` only soft-deletes its latest version, so
  `vault kv metadata delete` purges the six paths under `default/mlflow/`
  (`db`, `config`, `bifrost`, `seaweedfs`, `oidc`, `postgres`), as ADR 0036
  did for the job it removed. All six were purged on 2026-12-08.
- `null_resource.firewall["mlflow"]` has no destroy step, so
  `sudo ufw delete allow from 192.168.2.30 to any port 5050 proto tcp` runs
  on orangepi4a.

The nightly `pg_dumpall` dumps and the last `minio/mlflow/` mirror in GCS
keep a copy until the 180-day rule deletes them ([GCS backups](/components/gcs-backups.md)). kmctl's
`kmctl-knowledge-audit` caller stays in `vault_ci_callers`, without
`mlflow_user`, because kmctl's workflow still passes it as lab-auth's
`vault-role`, and lab-auth fails the job if Vault refuses the role. Its
"Get an MLflow token" step is `continue-on-error`, so the audit runs
untraced until `openobserve-ci-ingest` lands.

Everything below is history.

## How it was wired

- **Sign-in.** The `mlflow-oidc-auth` 11.5.0 plugin signed people in through
  Vault's `lab` provider, for the `operators` assignment only
  ([ADR 0037](/decisions/0037-mlflow-sign-in-uses-vault-oidc-through-mlflow-oidc-auth.md)).
  SDK clients sent a plugin access token as basic auth. Workloads sent a
  Vault identity token for the audience `mlflow`.
- **State.** Runs and traces in Postgres `mlflow`, the plugin's users and
  sessions in `mlflow_auth`, artifacts in the SeaweedFS bucket `mlflow`, and
  its session key, internal gateway token and KEK passphrase in Vault KV.
- **Judges.** MLflow's AI Gateway endpoint `bifrost` sent judge and Detect
  Issues calls to Bifrost on an Ollama-only key. A plugin patch let MLflow's
  own jobs reach `/gateway/`, and a `terraform_data` script made the endpoint
  with an operator-only bearer
  ([ADR 0038](/decisions/0038-mlflow-jobs-reach-the-gateway-through-a-plugin-patch.md)).
- **CI.** A `vault_ci_callers` entry with `mlflow_user` minted a one-hour
  identity token with literal claims. kmctl's audit was the only such caller
  ([ADR 0040](/decisions/0040-kmctl-s-audit-logs-in-to-vault-on-any-ref-to-mint-its-own-mlflow-token.md)).

## What bit people

- **Memory.** MLflow's default Huey job engine started a consumer per job
  type, 1.64 GiB before any job ran, and OOM-looped the task at 768 MB on
  2026-12-03. The executor engine booted at about 730 MB, and each job was a
  200 MB subprocess. Unfinished jobs ran again at every boot, so one that
  OOMed the task looped it (`spike:mlflow-oom/3`, `/4`).
- **Admin came from the provider's `admin_source`.** The plugin granted admin
  from group claims only for a provider with `admin_source: claims`.
- **One provider skipped the identity pin.** With only one provider in its
  file, the plugin accepted any bearer whose email named a user
  (`spike:mlflow-kmctl-traces/4`).
- **Name the Postgres driver.** SQLAlchemy 2.1 maps a bare `postgresql://` to
  psycopg 3, which the image did not ship.
- **Removal order.** `terraform_data.mlflow_gateway_endpoint` was deleted
  outright, not given `count = 0` or a `removed` block, so its destroy
  provisioner never called the deleted script.

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- loop tickets `mlflow-tracing`, `mlflow-oom`, `mlflow-gateway-endpoint`,
  `mlflow-bifrost`, `mlflow-kmctl-traces` and `mlflow-removal`, their plans
  and spikes under `.loop/`
- the removed files: `deployments/applications/services/mlflow.hcl`,
  `applications/mlflow/` and `scripts/mlflow_gateway_endpoint.sh`, in git
  history before `mlflow-removal`
