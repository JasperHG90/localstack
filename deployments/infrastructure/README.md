# deployments/infrastructure

This Terraform root runs the cluster's shared services: Vault mounts and
identity, the OIDC provider, brokered machine roles, PostgreSQL, SeaweedFS,
the HAProxy edge, monitoring, NATS, Redis, ACME and the backup jobs. The
applications root reads from it, so deploy this root first when a change
spans both.

## Before you start

- Copy `vars/prod.tfvars.example` to `vars/prod.tfvars` and fill it in. It is
  gitignored.
- The firewall resources SSH to each node with `.ssh/id_rsa` at the
  repository root.
- Run `gcloud auth application-default login` once. The Google provider
  reads those credentials, and `localstack env` does not set them. See
  [How to apply a backup infrastructure change](../../docs/how-to/apply-a-backup-infrastructure-change.md).

## Deploy a change

Apply a saved plan, never `just apply` or a bare `terraform apply`. Both plan
again and wait for `yes`, so what gets applied may differ from what you read.

1. Log in to Vault, as in
   [How to log in to Vault](../../docs/how-to/log-in-to-vault.md).
2. In a fresh checkout or worktree, initialize the backend once:

   ```sh
   just init
   ```

3. Plan to a file outside the repo, in the same shell call as `localstack env`:

   ```sh
   eval "$(uv run localstack env)" &&
     terraform plan -var-file=./vars/prod.tfvars -out /tmp/infra.tfplan
   ```

4. Read the plan. Every `null_resource.firewall[...]` is replaced on every
   apply, because its `always_run` trigger is a timestamp. Account for every
   other resource it lists before going on.
5. Apply that file:

   ```sh
   eval "$(uv run localstack env)" && terraform apply /tmp/infra.tfplan
   ```

6. Delete `/tmp/infra.tfplan`. A saved plan holds secrets in plain text.

If an apply fails with a 403, a short-lived token expired while you read the
plan. Plan again.

## What an apply does

- An update to `nomad_job.seaweedfs` restarts SeaweedFS. Wait until
  `192.168.2.29:8333` accepts connections before planning the applications
  root, or that plan fails reading IAM users.
- A jobspec under `services/` is folded whole into its `nomad_job`, comments
  included, so any edit to it re-registers the job. See
  `.claude/rules/terraform-file-layout.md`.
- Removing a firewall rule needs a manual `ufw delete` on the node.
  `always_run` only re-runs `ufw allow`. See
  [How to narrow the monitoring firewall rules](../../docs/how-to/narrow-the-monitoring-firewall-rules.md).
