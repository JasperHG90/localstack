---
type: plan
title: 'Plan: mlflow-removal'
description: Remove MLflow and drop its data across both Terraform roots, the image, the tests, the docs and the knowledge bundle, before OpenObserve takes its slot on orangepi4a.
slug: mlflow-removal
depends_on: []
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:48:58+00:00'
---

# mlflow-removal

Relayed from: none

## Intent

Split from `mlflow-to-openobserve` by plan.split. The operator chose to run
it first, so OpenObserve can take MLflow's slot on orangepi4a; LLM traces
have no store between this ticket and `mlflow-to-openobserve`, which the
operator accepted. The operator drops MLflow's data. Use
`.okf/components/mlflow.md` as the checklist and remove: the `mlflow` and
`mlflow_auth` Postgres databases and role, the `mlflow` bucket and its
durable-bucket and backup entries, every `default/mlflow/` KV path, the OIDC
client, the `mlflow-terraform` and `ci-mlflow-*` roles and policies, the
`mlflow_user` field of `vault_ci_callers`, the HAProxy route, the dash tile,
`applications/mlflow/`, `scripts/mlflow_gateway_endpoint.sh`, the MLflow
tests and the MLflow docs. Judges, Detect Issues and the AI Gateway are lost
on purpose. kmctl's audit (ADR 0040) has no trace sink until
`openobserve-ci-ingest` lands. MLflow frees 1536 MB reserved on orangepi4a.
kmctl's caller: the `kmctl-knowledge-audit` entry in `vault_ci_callers`
(`deployments/infrastructure/variables.tf`) stays, without `mlflow_user`,
because its lab-auth login also puts kmctl's audit on the tailnet to reach
Bifrost; removing the entry would fail every kmctl audit run. kmctl's
`knowledge-audit.yml` (in JasperHG90/kmctl) runs its "Get an MLflow token"
step with `continue-on-error: true` and writes the OTEL variables only on
success, so after the apply the audit runs untraced, not failed. That
workflow change is for kmctl's repository once `openobserve-ci-ingest`
lands.

Two jobspec header comments name MLflow as a past copy of the oauth2-proxy
pattern (`deployments/infrastructure/services/oauth2-proxy.hcl`,
`deployments/infrastructure/services/oauth2-proxy-registry-ui.hcl`). They
stay as written: editing a comment in a jobspec re-registers the job
(`.claude/rules/terraform-file-layout.md`), and restarting both sign-in
proxies is a bigger cost than a stale history note. r1 excludes those two
files.

The outcome: `terraform plan` in both roots names no `mlflow` resource, and
no `mlflow` match is left under `deployments/`, `cli/`, `scripts/`,
`applications/` or `docs/`.

## Problems

- P1: MLflow leaves two databases, a bucket, five KV paths, an OIDC client, CI roles, a custom image with a plugin patch, a gateway script, a dash tile, tests and docs to keep current

## Goals

- G1: Nothing of MLflow is left in the cluster, the Terraform state or the repo

## Outcomes

### O1: MLflow and its data are removed from both roots, the image build, the tests and the docs
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/mlflow.hcl`, `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `deployments/applications/database.tf`, `deployments/applications/storage.tf`, `deployments/applications/services/dash/tiles.json`, `applications/dash/backend/tests/test_tiles.py`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/identity.tf`, `deployments/infrastructure/machine_roles.tf`, `deployments/infrastructure/variables.tf`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/services/haproxy.hcl`, `deployments/infrastructure/services/backup-s3.hcl`, `deployments/infrastructure/services/restore-s3.hcl`, `applications/mlflow/Dockerfile.mlflow`, `scripts/mlflow_gateway_endpoint.sh`, `cli/tests/test_mlflow_tracing.py`, `cli/tests/test_mlflow_gateway_endpoint_script.py`, `cli/tests/test_restore_s3.py`, `cli/tests/test_seaweedfs_buckets.py`, `cli/tests/test_backup_coverage.py`, `cli/tests/test_lab_auth_action.py`, `cli/tests/fixtures/haproxy_cfg.py`, `cli/tests/fixtures/capture/jobs_statuses.json`, `cli/tests/__snapshots__/test_monitor_tui/*.raw`, `.okf/components/mlflow.md`, `docs/how-to/send-traces-to-mlflow.md`, `docs/how-to/trace-a-github-workflow-in-mlflow.md`, `docs/how-to/find-issues-in-mlflow-traces.md`, `docs/how-to/call-bifrost-from-a-github-workflow.md`, `docs/how-to/run-a-backup-job-on-demand.md`, `docs/reference/gcs-backups.md`, `docs/reference/github-actions.md`, `docs/reference/edge-routes.md`, `docs/README.md`, `ROADMAP.md`, `applications/dash/backend/tests/test_tiles.py`, `cli/tests/api/test_haproxy.py`, `cli/tests/fixtures/capture/consul_catalog.json`, `cli/tests/fixtures/capture/consul_health.json`
- checked by: `terraform plan` in both roots naming no `mlflow` resource after apply, the databases and bucket gone, `uv run --directory cli pytest` green, `kmctl check`, and no `mlflow` match under the named folders
- seen by: operator

### O2: A decision record retires MLflow for OpenObserve, and the knowledge bundle stops naming MLflow
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `kmctl new`, `kmctl supersede`, `.okf/architecture/cluster-c4.md`, `.okf/architecture/cluster-c4/ai.drawio`, `cli/tests/test_cluster_c4.py`, `.okf/nodes/placement.md`, `.okf/nodes/orangepi4a.md`, `.okf/nodes/index.md`, `.okf/components/bifrost.md`, `.okf/components/vault-oidc-provider.md`, `.okf/summary.md`, `.okf/manifesto.md`, `.okf/components/seaweedfs.md`, `.okf/components/gcs-backups.md`
- checked by: `kmctl check`, `cli/tests/test_cluster_c4.py` and `just pre_commit`; the draft record supersedes ADR 0037, 0038 and 0040 and records the operator's choices: data dropped, removal before OpenObserve is up, and no LLM or CI trace store until `mlflow-to-openobserve` and `openobserve-ci-ingest` land
- seen by: operator

## Could invalidate this plan

- none
