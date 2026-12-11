# deployments/applications

This Terraform root runs the application jobs, their databases and roles,
SeaweedFS buckets, Vault KV secrets, the registry, Loki and OpenObserve. It
reads services the [infrastructure root](../infrastructure/README.md) runs, so
when a change spans both roots, deploy that one first.

Application source is in `applications/<app>/`. This root holds only the
jobspecs in `services/` and the files Terraform reads when it deploys.

## Before you start

- Copy `vars/prod.tfvars.example` to `vars/prod.tfvars` and fill it in. It is
  gitignored.
- The firewall resources SSH to each node with `.ssh/id_rsa` at the
  repository root.

## Deploy a new image

1. Bump the app's tag in `services.tf`, for example `dash_backend_version` or
   `driftwatch_image`. The app's justfile reads the tag from there.
2. Build and push the image from the app's folder, as its README says, for
   example `cd applications/dash && just rebuild-backend`.
3. Deploy this root as below.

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
     terraform plan -var-file=./vars/prod.tfvars -out /tmp/apps.tfplan
   ```

4. Read the plan and account for every resource it lists. A
   `null_resource.firewall[...]` here is replaced only when its rules or host
   change.
5. Apply that file:

   ```sh
   eval "$(uv run localstack env)" && terraform apply /tmp/apps.tfplan
   ```

6. Delete `/tmp/apps.tfplan`. A saved plan holds secrets in plain text.

If an apply fails with a 403, a short-lived token expired while you read the
plan. Plan again.

## What an apply does

- A jobspec under `services/` is folded whole into its `nomad_job`, comments
  included, so any edit to it re-registers the job. See
  `.claude/rules/terraform-file-layout.md`.
- Removing a firewall rule needs a manual `ufw delete` on the node. The
  comment above `null_resource.firewall` in `services.tf` has the steps.
