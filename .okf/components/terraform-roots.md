---
type: component
title: The two Terraform roots
description: "deployments/infrastructure and deployments/applications are separate Terraform roots with separate Consul-stored state and no remote-state link. Applications reads what infrastructure made by static name through Vault and the Consul catalog, so infrastructure is applied first and a few literals must be kept equal by hand."
tags: [terraform, consul, vault, state, pre-commit, deployer]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: infra-backend
    resource: deployments/infrastructure/backend.tf
  - id: apps-providers
    resource: deployments/applications/providers.tf
  - id: apps-services
    resource: deployments/applications/services.tf
  - id: apps-database
    resource: deployments/applications/database.tf
  - id: infra-machine-roles
    resource: deployments/infrastructure/machine_roles.tf
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: enable-consul-secrets
    resource: bootstrap/playbooks/enable_consul_secrets.yml
  - id: tf-validate
    resource: scripts/tf_validate.sh
  - id: pre-commit
    resource: .pre-commit-config.yaml
  - id: root-justfile
    resource: justfile
  - id: cli-env
    resource: cli/src/localstack_cli/commands/env.py
---

# The two Terraform roots

Two roots deploy everything above the HashiStack itself. They keep separate
state, and nothing in Terraform links them. Applications finds what
infrastructure made by reading it back out of Vault and the Consul catalog
under fixed names. So infrastructure is applied first, and a handful of
literals must match across roots with no check behind them.

How the `.tf` files inside a root are split is the local rule
`.claude/rules/terraform-file-layout.md`. It is not repeated here.

## What each root owns

`deployments/infrastructure` owns the platform the apps stand on:

- the `secret` KV2 mount (`vault_mount.kvv2`, `secrets.tf`) that every KV
  write in both roots lands in
- every Nomad dynamic host volume, including those mounted by application
  jobs (`services.tf`)
- the platform jobs: postgres, seaweedfs, haproxy, prometheus,
  alloy, node-exporter, the two oauth2-proxy instances, nats, redis, acme,
  the two backup jobs and `restore-s3`
- Vault identity, the OIDC provider and every OIDC client (`identity.tf`,
  `oidc.tf`), and the machine roles Vault brokers (`machine_roles.tf`)
- Vault's Redis database secrets engine and its `cache-*` roles (`database.tf`)
- the GCS backup bucket and its service account (`storage.tf`, the only use
  of the `google` provider, which needs the gcloud credentials the
  devcontainer bind-mounts)

`deployments/applications` owns the workloads that change weekly: hermes,
registry, embark, openviking, ov-dash,
ov-sync-consumer, driftwatch, dash, registry-ui and bifrost; their SeaweedFS
buckets, users and keys (`storage.tf`, through the `hashicorp/aws` provider);
their Postgres roles and databases (`database.tf`); the `postgres/` Vault
database engine, its `vault-dbengine-admin` role and one Vault role per job
(`database.tf`), the one Vault mount outside infrastructure
([ADR 0060](/decisions/0060-the-postgres-database-engine-lives-in-the-applications-root.md));
and the Bifrost virtual keys.

## State and credentials

Both roots declare an empty `backend "consul" {}`. The address and path come
from each root's `vars/backend-config.hcl` at `terraform init`:
`terraform/infrastructure` and `terraform/applications` on the Consul server at
`192.168.2.30:8500`. Consul also holds Vault's storage (`vault/`), so one Consul
outage takes out Vault and both states at once. U4 treated it that way: snapshot
before and after, and a clean `terraform plan` in both roots as the proof that
state survived. No scheduled Consul snapshot job exists.

The Terraform recipes in `deployments/*/justfile` run
`eval "$(localstack env)"` before `terraform`. That exports four values from the
CLI session:

- `VAULT_TOKEN`: the operator's userpass session, carrying the `developer`
  policy. F11 wrote that policy to cover both roots and retire the root token.
- `NOMAD_TOKEN`: brokered from `nomad/creds/deploy`.
- `CONSUL_HTTP_TOKEN` and `CONSUL_TOKEN`: brokered from `consul/creds/deploy`.

The eval only reaches `terraform` in a recipe with a bash shebang, because
`just` runs each line of a plain recipe in its own shell. Every infrastructure
recipe and applications' `apply` have one. Applications' `init`, `destroy` and
`state_rm` do not, so they run with whatever tokens the calling shell already
holds. Infrastructure calls `uv run localstack env`, applications calls bare
`localstack env`, and applications has no `plan` recipe.

The brokered tokens are narrow, and that shapes what a root can add:

- The Consul `deploy` policy is written by Ansible, not Terraform
  (`bootstrap/playbooks/enable_consul_secrets.yml`). It grants write on
  `terraform/` and sessions, which is all the state backend needs. It also
  grants read on exactly two services, `seaweedfs` and `postgres-db`, plus
  `node_prefix` read. Its `minio` grant went in `minio-removal`. A new `data "consul_service"` in applications will be
  denied until that playbook grows a line and is re-run.
- The Nomad `deploy` policy (`nomad_acl_policy.deploy`, `machine_roles.tf`)
  allows `submit-job`, `read-job`, `dispatch-job` (for the parameterized
  `restore-s3` job, since 2026-10-20), `read-logs` (for `nomad alloc logs`
  from a `localstack login` shell, since 2026-12-12), the `host-volume-*`
  capabilities and `mount-readwrite` on every host volume, and nothing else.
  Any Nomad ACL resource must use `provider = nomad.manage`, the aliased
  provider fed by a freshly brokered management token.

The `NO depends_on HERE, DELIBERATELY` block in `machine_roles.tf` records the
one measured trap in that alias: deferring the token read to apply time makes
refresh configure the provider from the last run's token, which died at its
30 minute lease. It 403s only when more than 30 minutes have passed, so it
reads as intermittent. Each plan also mints a management token that lives
until its lease ends.

## How applications reads infrastructure

There is no `terraform_remote_state` anywhere. The channels are:

| What applications needs | How it gets it | Written by |
|---|---|---|
| SeaweedFS and Postgres addresses | `data "consul_service"` for `seaweedfs` and `postgres-db` | the infra jobs registering in Consul |
| SeaweedFS and Postgres admin credentials | `ephemeral "vault_kv_secret_v2"` at `default/seaweedfs/admin` and `default/postgres/localstack` | `deployments/infrastructure/secrets.tf` |
| The OIDC client id for the Hermes dashboard | `data "vault_identity_oidc_client_creds"` by client name | `deployments/infrastructure/oidc.tf` |
| A host volume to mount | the volume name in the jobspec | `deployments/infrastructure/services.tf` |
| Vault JWT roles for its jobs | the role name in the jobspec | `deployments/infrastructure/machine_roles.tf` |
| Which jobs may read `postgres/creds/<job>` | `local.postgres_dynamic_consumers` written in both roots, kept equal by `cli/tests/test_postgres_dynamic_credentials.py` | both `deployments/applications/database.tf` and `deployments/infrastructure/machine_roles.tf` |

The `aws` (SeaweedFS), `postgresql` and `bifrost` providers in
`deployments/applications/providers.tf` are configured from these reads. So a
plan of applications fails at provider setup, before any resource, when
SeaweedFS or Postgres is not registered in Consul or when the externally seeded
`default/bifrost/credentials` is missing. The `bifrost` provider also reads
`null_resource.bifrost_ready`, which polls Bifrost's `/health` after each
redeploy. Provider blocks take no `depends_on`, and the comment in
`providers.tf` explains why a resource reference is used instead.

Some values are literals that must equal something in the other root, and the
only link is a comment beside each:

- `openviking_account` and `openviking_user` on `nomad_job.hermes` must equal
  the `hermes` entry of infrastructure's `var.vault_openviking_workloads`.
- `hermes_dashboard_public_url` must equal infrastructure's
  `hermes_dashboard_redirect_url` minus `/auth/callback`.
- The upstreams of the two oauth2-proxy jobs in
  `deployments/infrastructure/services.tf` are loopback addresses for dash
  and registry-ui in applications, each colocated with its proxy.
- HAProxy's `openobserve` and `dex` backends in
  `deployments/infrastructure/services/haproxy.hcl` are literal
  `192.168.2.29:5080` and `192.168.2.47:5556`. They must match the node and
  port of `nomad_job.openobserve` and `nomad_job.dex` in applications.
- Apart from SeaweedFS and Postgres, which come from the Consul catalog, every
  node address is a literal (`*_host = "192.168.2.50"`). The node map is
  [node placement](/nodes/placement.md).

## Apply order

Apply infrastructure, then applications. A fresh cluster also needs secrets
seeded by hand. The Bifrost ones are `default/bifrost/credentials`,
`ollama-personal`, `ollama-xebia` and `gemini` (the commands are in a comment
inside `nomad_job.bifrost`). The Hermes ones are the paths its jobspec names:
`default/hermes/telegram`, `email` and `nomad`. Hermes's GitHub token comes
from the `github/` mount (vault-plugin-secrets-github), which needs the
plugin binary from the `vault_server` Ansible role before infrastructure
applies, then the App from `scripts/github_app_create.py` and its
installation id in `github_app_installation_id` before a second apply
creates the `hermes` permission set and the refresher's role. Apply the
applications root only after that second apply: the hermes job asks Vault
for the `hermes-github` role, and its alloc fails while the role is missing.

Infrastructure cannot plan without `default/bifrost/credentials` either,
because `deployments/infrastructure/secrets.tf` reads it with a data source.
On an empty Vault that is circular: the `secret` mount it reads from is
created by the same root. The mount has to exist and the secret has to be
seeded before a full plan succeeds, and no runbook in the repo writes that
order down.

Reverse flow exists in one place. Infrastructure copies
`default/bifrost/credentials` into `default/prometheus/bifrost-admin`
(`deployments/infrastructure/secrets.tf`), because Prometheus's workload policy
only reads its own prefix. Rotating the Bifrost admin password without an
infrastructure apply leaves Prometheus scraping with the old one.

Ending every Hermes dashboard session is the other two-root operation: replace
the OIDC client in infrastructure, then apply applications so the job picks up
the new client id (`deployments/infrastructure/oidc.tf`).

## Inputs that are not in git

- `vars/prod.tfvars` in each root is gitignored (`**/vars/prod.tfvars`).
  `prod.tfvars.example` beside it lists the keys. Both need `secret_mount`.
  Infrastructure also needs `gcp_project` and `gcs_backup_bucket`.
  Applications also needs the Hermes identity values,
  `telegram_alert_chat_id` and `bifrost_unmonitored_keys`.
- `.ssh/id_rsa` at the repo root. Both roots carry a `null_resource.firewall`
  that runs `sudo ufw allow` over SSH, and `file()` reads that key, so even
  `terraform validate` fails without it. `just worktree_setup <path>` symlinks
  the key and copies both tfvars into a loop worktree for this reason.
- `.terraform.lock.hcl` is gitignored (`deployments/.gitignore`). Provider
  versions are fixed only by the `~>` constraints in `providers.tf`, so two
  machines can resolve different patch releases. Neither root declares the
  `random` provider it uses, so it resolves to the latest `hashicorp/random`.

The firewall rules only ever add. Deleting an entry leaves the rule on the node.
The two roots also differ in when they re-run: infrastructure's
`null_resource.firewall` carries a `timestamp()` trigger, so every apply re-adds
its rules and heals a rule another ufw write dropped. Applications' triggers
only on a change to the rule list or host, so its rules do not heal. [ufw rules
outside user.rules](/practices/ufw-rules-outside-user-rules.md) has the measured
behavior.

## Gates

`.pre-commit-config.yaml` runs two Terraform hooks on any `.tf` change:

- `terraform-fmt`: `terraform fmt -check -recursive` over the whole tree.
- `terraform-validate`: `scripts/tf_validate.sh`, which validates
  `deployments/infrastructure` and `deployments/applications` offline. It runs
  `init -backend=false` only when a root has no `.terraform/` yet, so it never
  touches Consul. If that init fails, it removes the `.terraform/` the init
  left, so the next run inits again. A root that is already initialized
  validates against whatever provider schemas it holds.

  The init reads providers with `-plugin-dir` from
  `~/.cache/tf-validate/plugins` (under `$XDG_CACHE_HOME` when set), which
  every checkout shares, so a fresh worktree validates with the registry
  down. Where a root has a lock file, that init still installs only the
  pinned versions and refuses bytes that do not match its hashes. Only a
  provider missing from the directory sends the script to the registry: one
  networked init fills a `fill.*` staging directory beside it, and each
  finished provider directory is renamed in. A fill that is cut off therefore
  never leaves a partial entry, which matters because a worktree has no lock
  file to check cached bytes against. Entries are never replaced or removed,
  because the `.terraform/` of each root initialized this way links to them.
  Deleting the directory to reclaim space breaks those roots until their
  `.terraform/` is deleted too. Two lands went red on registry timeouts on
  2026-12-11 before this.

Neither hook plans. A change that validates can still fail at plan on a
missing grant, a missing catalog entry or a missing seeded secret.

Moving blocks between files in a root is checked with
`scripts/tf_block_diff.py` and a final `terraform plan` reporting no changes,
as the file-layout rule describes. Commit `8a54775` was the move that split
infrastructure's 17 files, 10 of them named after a feature, into the current
subsystem files.

## Deployer tickets

F7, F12 and F13, which would each have given a root a narrower Vault identity,
were dropped. F8, moving the Nomad and Consul providers fully onto brokered
tokens, was blocked on a design fork when `5b2ed1b` reset the loop, and the
current loop carries none of these tickets. The credential side of both roots is
[the deployer credentials](/components/deployer-credentials.md). The ufw
behavior is also in [the host firewall](/components/host-firewall.md), and the
volumes in [host volumes](/components/host-volumes.md).

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- loop ticket `F6-foundation-vault-consul-secrets-engine` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `F11-foundation-human-read-role` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `U4-upgrade-consul-2x` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
