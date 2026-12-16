---
type: decision
title: "ADR 0043: Retire MLflow; OpenObserve becomes the trace store"
description: "MLflow is removed and its data dropped, before OpenObserve takes its orangepi4a slot as the trace store. Traces have no store in between."
tags: [adr, decision, mlflow, openobserve, tracing, orangepi4a]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-08T15:09:29Z
status: stable
sources:
  - resource: "deployments/applications/services.tf"
  - resource: "deployments/applications/database.tf"
  - resource: "deployments/applications/storage.tf"
  - resource: "deployments/infrastructure/oidc.tf"
  - resource: "deployments/infrastructure/machine_roles.tf"
  - resource: "deployments/infrastructure/variables.tf"
related:
  - /decisions/0035-lab-auth-can-join-the-tailnet-without-a-vault-login.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:20Z
---

# ADR 0043: Retire MLflow; OpenObserve becomes the trace store

## Context

MLflow held the cluster's LLM traces on orangepi4a
([MLflow](/components/mlflow.md)). It cost more than it gave. It reserved
1536 MB, booted at about 730 MB before any job ran, and OOM-looped at 768 MB
on 2026-12-03. It needed our own image with a patched plugin. The operator
chose OpenObserve as the trace store: one open-source Rust binary that keeps
its data keyless in SeaweedFS, deployed by `mlflow-to-openobserve`.

OpenObserve needs a node. firebat has no CPU to spare, and ubuntu has 136 MB
unallocated. orangepi4a has room only once MLflow leaves.

### Who this affects

The operator, who loses the MLflow UI and its traces. Apps and workflows that
sent traces to MLflow, kmctl's knowledge audit among them.

## Decision

We remove MLflow from both Terraform roots now, before OpenObserve runs, and
drop its data. Freeing orangepi4a first is the only way to place OpenObserve
without new hardware. We rejected running both side by side, since no node
has room, and rejected migrating MLflow's traces, since nothing reads them.

- Both roots **MUST** drop every MLflow resource: its databases `mlflow` and
  `mlflow_auth` and their role, the `mlflow` bucket and its backup entries,
  every `default/mlflow/` KV path, the OIDC client, the `mlflow-terraform` and
  `ci-mlflow-*` roles and policies, the HAProxy route and the job.
- After the applies, `vault kv metadata delete` **MUST** purge the six
  `default/mlflow/` paths, because a destroy only soft-deletes their latest
  version, and the ufw rule for port 5050 on orangepi4a **MUST** be deleted
  by hand, because `null_resource.firewall` has no destroy step.
- `terraform_data.mlflow_gateway_endpoint` **MUST** be deleted outright, with
  no `removed` block, so its destroy provisioner never calls the deleted
  script.
- The `kmctl-knowledge-audit` caller in `vault_ci_callers` **MUST** stay,
  without `mlflow_user`, while kmctl's workflow passes
  `vault-role: kmctl-knowledge-audit` to lab-auth. lab-auth fails the job if
  Vault refuses the role, which carries only the `default` policy.
- A new trace sink **SHOULD** follow OpenObserve's own auth, not a patched
  plugin.

## Consequences

### What becomes easier

- orangepi4a gets back 1536 MB and 1000 MHz.
- No custom image, plugin patch or gateway script to keep current.
- Two databases, a bucket and some Vault roles fewer to back up.

### What becomes harder

- MLflow's judges, Detect Issues and AI Gateway are gone, on purpose.
  OpenObserve has no equivalent.
- LLM traces have no store until `mlflow-to-openobserve` lands. kmctl's CI
  traces have none until `openobserve-ci-ingest` lands. kmctl's audit still
  runs: its MLflow token step is `continue-on-error`, so it runs untraced.

### Risks we accept

- The traces and runs are lost. Only the nightly `pg_dumpall` dumps and the
  last GCS mirror of the bucket keep a copy, until the 180-day rule deletes
  them.
- SeaweedFS may refuse to delete the non-empty bucket. Emptying it by hand
  and applying again recovers.

## Revisit when

- OpenObserve cannot hold the trace volume in the memory MLflow freed.
- Someone needs LLM judges or issue detection on traces again.

## Supersedes

- [ADR 0037](0037-mlflow-sign-in-uses-vault-oidc-through-mlflow-oidc-auth.md): MLflow is removed, so its Vault sign-in through mlflow-oidc-auth goes with it.
- [ADR 0038](0038-mlflow-jobs-reach-the-gateway-through-a-plugin-patch.md): MLflow is removed, so its plugin patch, gateway script and judge endpoint go with it.
- [ADR 0040](0040-kmctl-s-audit-logs-in-to-vault-on-any-ref-to-mint-its-own-mlflow-token.md): MLflow is removed, so kmctl's audit mints no MLflow token, and its any-ref caller stays only because kmctl's workflow still names the role.

## Corrections

- 2026-12-16: the `kmctl-knowledge-audit` role carries more than `default`: it
  also mints the audit's own agentgateway token, so the caller stays for that.
