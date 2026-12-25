---
type: plan
title: 'Plan: memex-removal'
description: Remove deprecated memex from both Terraform roots, the cluster, the CLI tests, the docs and the knowledge bundle, keeping it only in the history that is kept as written.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T18:00:27+00:00'
slug: memex-removal
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# memex-removal

Relayed from: none

## Intent

memex is deprecated. The operator: "Memex is deprecated. Remove all traces of
it". Its job has been commented out since 2026-09-04 (`nomad job status memex`
answers 404 today), but both Terraform roots still declare what it would need
to come back, and 93 tracked files outside `.loop/` name it. This ticket
deletes all of it, so the cluster holds no memex resource, credential or data
and a reader finds memex only in the history the repo keeps as written. The
model is `minio-removal` (`.okf/decisions/0018-remove-minio.md`).

What each root destroys on apply, read from the code (the state backend
refused this session's token, so `terraform plan` must confirm the list):

- Applications root, 11 resources: `postgresql_database.database["memex"]`,
  `postgresql_extension.extension["memex__vector"]`,
  `postgresql_role.role["memex"]`, `random_password.password["memex"]`,
  `vault_kv_secret_v2.postgres_credentials["memex"]` (`default/postgres/memex`),
  `vault_kv_secret_v2.memex_db_credentials` (`default/memex/postgres`),
  `random_id.memex_admin_key`, `random_id.memex_writer_key`,
  `vault_kv_secret_v2.memex_auth_keys` (`default/memex/auth`),
  `bifrost_virtual_key.memex`, `vault_kv_secret_v2.bifrost_memex_key`
  (`default/memex/bifrost`). Also gone, with nothing to destroy:
  `data.vault_identity_oidc_client_creds.memex`, the
  `memex_auth_oidc_shape_check` output, `local.memex_auth_keys`,
  `local.memex_auth_oidc*`, `local.nomad_oidc_issuer` (memex was its only
  reader), the commented-out `nomad_job.memex` and its staging comment, the
  jobspec `deployments/applications/services/memex.hcl` and the folder
  `deployments/applications/services/memex/`.
- Infrastructure root, 7 resources: `vault_identity_oidc_key.memex_human`,
  `vault_identity_oidc_assignment.memex`, `vault_identity_oidc_client.memex`,
  `vault_identity_oidc_key_allowed_client_id.memex`,
  `vault_identity_group.app_user["app-memex-admins"]` and
  `["app-memex-readers"]`, `nomad_dynamic_host_volume.memex_data` (ready on
  jetson-orin-nano today). Updated in place: `vault_identity_oidc_provider.lab`
  (its `allowed_client_ids` lose memex) and `vault_identity_oidc_assignment.smoke`
  (its `group_ids` lose the two tiers). `local.app_user_groups` and
  `local.app_user_group_members` become empty maps, which `identity.tf` already
  calls a valid resting state, so the app-user scaffold stays for the next
  consumer.

Nothing else routes to memex: the HAProxy route, alert, Grafana rows, firewall
rule, Redis consumer entry and prometheus scrape were removed or commented out
before (`docs-refresh`), and no dash tile names it.

Apply order is fixed: applications root first, because its
`data.vault_identity_oidc_client_creds.memex` reads the client the
infrastructure root destroys. Then the infrastructure root. Then purge the
soft-deleted KV paths with `vault kv metadata delete` (every version of
`default/memex/postgres`, `default/memex/auth`, `default/memex/bifrost`,
`default/postgres/memex`), as `minio-volume-destroy` did for MinIO's keys.

Data. Destroying the database drops memex's stored memories, and destroying
the host volume deletes its directory on the Jetson (a host-volume destroy
removes the directory, `spike:minio-volume-destroy/1`). The nightly
`pg_dumpall` backup copies every database, so GCS holds memex's database for
as long as the dumps are kept. The operator decided on 2026-11-29 to destroy
both: no `terraform state rm`, no `removed` block, no follow-up ticket.

Comments in other files that cite memex as a precedent go wrong once
`memex.hcl` is gone, so they are rewritten to stand on their own: in
`deployments/applications/services/embark.hcl`,
`deployments/applications/services/dash.hcl`,
`deployments/infrastructure/services/prometheus.hcl`, the `nomad_acl_policy.deploy`
heredoc in `deployments/infrastructure/machine_roles.tf`, and plain `###`
comments across both roots. Per `.claude/rules/terraform-file-layout.md` the
first three are jobspecs and the fourth is a policy body, so each edit
re-registers embark, dash and prometheus and rewrites the deploy policy once,
with no change to what they do. No `.tf` file is added. The
`hermes_digest_email` variable stays (Hermes reads it); only its description
loses "Memex".

Kept on purpose, and the guard test allows exactly these:

- Everything under `.loop/`.
- Decision records, kept as written: ADRs 0005, 0006, 0011, 0018 and 0029, and
  `.okf/decisions/index.md`, which repeats 0005's description.
- Past lines in `.okf/log.md`.
- `.okf/components/memex.md`, marked `status: deprecated` and rewritten as
  history, like `.okf/components/minio.md`. It cannot be deleted: ADR 0018
  links to it and a decision body cannot change.
- The `memex_oidc.tf` example in `.claude/rules/terraform-file-layout.md`. It
  quotes file names that existed when the rule measured the failure; renaming
  them would make the measurement false.
- The `memex.md` entry in `.okf/components/index.md`, which `kmctl check --fix`
  generates from that page and `kmctl check` requires.
- The new decision record and its log line.

The memex lines in the operator's own notes, `TODO.md` and
`ideas/feed_hand.md`, are deleted, not reworded (operator's choice).

Outcome: after both applies, `terraform plan` reports no changes in either root
(the always-run firewall rules aside), Nomad lists no `memex_data`, Vault has
no `default/memex/*` path, Bifrost lists no `memex` virtual key,
`new:cli/tests/test_no_memex.py` finds memex in no tracked file outside the
allowlist above, and `just pre_commit` and `uv run --directory cli pytest`
pass.

## Problems

- P1: The applications root still declares memex's database, role, KV secrets, Bifrost virtual key, OIDC config, jobspec and commented-out job
- P2: The infrastructure root still declares memex's OIDC client, signing key, assignment, two user groups and the `memex_data` host volume
- P3: CLI tests, fixtures, snapshots and the dash tile test use memex as their sample service or name it, and the staged-memex tests guard a state that is ending
- P4: `docs/`, `.okf/`, `README.md`, `ROADMAP.md`, `TODO.md`, `ideas/` and the architecture drawio tell readers memex is staged and how to use it

## Goals

- G1: The cluster holds no memex resource, credential or data
- G2: Nothing outside the kept history names memex, and a test keeps it that way

## Outcomes

### O1: The applications root declares nothing of memex and its apply destroys memex's database, secrets and Bifrost key
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `deployments/applications/database.tf`, `deployments/applications/variables.tf`, `deployments/applications/services/memex.hcl`, `deployments/applications/services/memex/auth_oidc.json`, `deployments/applications/services/memex/auth_keys.json`, `deployments/applications/services/embark.hcl`, `deployments/applications/services/dash.hcl`, `deployments/applications/services/embark/Dockerfile.embark`, `deployments/applications/services/embark/README.md`, `scripts/bifrost_smoke.py`
- checked by: `terraform fmt -check` and `scripts/tf_validate.sh` pass; `terraform plan` lists exactly the 11 destroys in the intent plus the comment-only embark and dash updates; after apply a second plan reports no changes, `vault kv list secret/default/memex` finds nothing after the purge, and `scripts/bifrost_smoke.py` passes without `memex` in `EXPECTED_VIRTUAL_KEYS`
- seen by: operator

### O2: The infrastructure root declares nothing of memex and its apply destroys memex's OIDC client, key, groups and host volume
- kind: behaviour
- goal: G1
- fixes: P2
- needs: O1
- touches: `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/identity.tf`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/database.tf`, `deployments/infrastructure/machine_roles.tf`, `deployments/infrastructure/services/prometheus.hcl`
- checked by: `terraform fmt -check` and `scripts/tf_validate.sh` pass; `terraform plan` lists exactly the 7 destroys in the intent plus the in-place updates to `vault_identity_oidc_provider.lab`, `vault_identity_oidc_assignment.smoke`, `nomad_acl_policy.deploy` and `nomad_job.prometheus`; after apply a second plan changes only the always-run firewall rules, and `nomad volume status -type host` lists no `memex_data`
- seen by: operator

### O3: CLI tests and fixtures use live services, and a guard test fails on any new memex mention
- kind: support
- goal: G2
- fixes: P3
- needs: O1, O2, O4
- touches: `new:cli/tests/test_no_memex.py`, `cli/tests/test_memex_staged.py`, `cli/tests/test_cluster_c4.py`, `cli/tests/test_health_rules.py`, `cli/tests/test_monitor_tui.py`, `cli/tests/api/test_grants.py`, `cli/tests/api/test_haproxy.py`, `cli/tests/api/test_services.py`, `cli/tests/cluster/test_live.py`, `cli/tests/commands/test_read_commands.py`, `cli/tests/fixtures/haproxy_cfg.py`, `cli/tests/fixtures/capture/consul_catalog.json`, `cli/tests/fixtures/capture/consul_health.json`, `cli/tests/fixtures/capture/jobs_statuses.json`, `cli/tests/__snapshots__/test_monitor_tui/*.raw`, `deployments/applications/services/dash/backend/tests/test_tiles.py`
- checked by: `uv run --directory cli pytest` passes with `cli/tests/test_memex_staged.py` deleted and `new:cli/tests/test_no_memex.py` scanning every tracked file outside the allowlist in the intent, including a check that the scan reads a file it allows
- seen by: calling code

### O4: Docs and the knowledge bundle describe a cluster without memex, and a decision record says why it went
- kind: behaviour
- goal: G2
- fixes: P4
- needs: O1, O2
- touches: `docs/how-to/log-in-to-memex-from-a-laptop.md`, `docs/how-to/revoke-memex-human-tokens.md`, `docs/how-to/verify-memex-oidc.md`, `docs/how-to/add-an-app-user-tier.md`, `docs/how-to/add-a-vault-oidc-client.md`, `docs/how-to/README.md`, `docs/README.md`, `docs/explanation/vault-login-mfa.md`, `docs/explanation/vault-oidc-tokens.md`, `docs/explanation/workload-identity.md`, `docs/reference/cluster-roles.md`, `docs/reference/nats.md`, `docs/reference/vault-human-auth.md`, `docs/reference/vault-login-mfa.md`, `.okf/components/memex.md`, `.okf/components/*.md`, `.okf/architecture/cluster-c4.md`, `.okf/architecture/deployment-layers.md`, `.okf/nodes/jetson-orin-nano.md`, `.okf/nodes/placement.md`, `.okf/practices/plan-premise-sweep.md`, `.okf/practices/terraform-write-only-credentials.md`, `.okf/proposals/*.md`, `.okf/handoffs/passwordless-postgres-ticket-planning.md`, `.okf/summary.md`, `.okf/log.md`, `new:.okf/decisions/0036-remove-memex.md`, `.okf/decisions/index.md`, `README.md`, `ROADMAP.md`, `TODO.md`, `ideas/feed_hand.md`, `assets/localstack-architecture.drawio`
- checked by: the three memex how-tos are deleted and `kmctl check --fix` regenerates `docs/how-to/README.md` without them; `kmctl check` passes; `new:cli/tests/test_no_memex.py` passes; the slop scan in `.claude/rules/slop-scan-for-docs.md` passes on every changed page
- seen by: operator

## Could invalidate this plan

- none
