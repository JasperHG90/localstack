---
type: proposal
title: "Rename localstack to homestack"
description: "Unbuilt plan to rename the project and its CLI from localstack to homestack, because the name clashes with the AWS emulator, in three layers of rising cost: the CLI and branding, the GitHub repository, and names inside the running cluster."
tags: [proposal, naming, cli, branding, github, vault]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-08T15:43:18Z
stale_after: 2027-06-08T15:43:18Z
sources:
  - resource: "cli/pyproject.toml"
  - resource: "cli/src/localstack_cli"
  - resource: "deployments/infrastructure/machine_roles.tf"
  - resource: "deployments/applications/services.tf"
  - resource: "applications/ov-sync-consumer/go.mod"
  - resource: "bootstrap/roles/consul_server/templates/consul.hcl.j2"
---

# Rename localstack to homestack

## Problem

The project and its CLI are both called `localstack`. LocalStack is also a
well-known AWS emulator, so the name misleads anyone who meets this repository
or its CLI cold. The name `homestack` says what the project is: a homelab
cluster.

The name appears about 2,400 times in 575 tracked files, measured with
`git grep -io localstack` on 2026-12-08. It means three different things, and
each costs a different amount to change:

1. The CLI and its branding: the `localstack_cli` package, the `localstack`
   command, the `LOCALSTACK_*` environment variables and `~/.localstack`.
2. The GitHub repository `JasperHG90/localstack`, which Vault, SeaweedFS and
   OpenViking trust by name.
3. Names inside the running cluster: the Nomad and Consul datacenter, the
   Postgres database and user, the Unix user on the nodes, the
   `localstack.local` host name and the Grafana dashboard UIDs.

About 240 of the 575 files are `.loop/` history, which the loop harness owns.
They stay as written.

## Proposal

Rename layers 1 and 2 in one change. Leave layer 3 alone.

### Layer 1: CLI and branding

- `git mv cli/src/localstack_cli cli/src/homestack_cli` and rewrite the
  imports in about 40 source and 50 test files. In `cli/pyproject.toml`,
  change the project `name`, the `localstack` script entry, the `_lazy`
  module path and the runbook include path.
- Rename `LOCALSTACK_HOME`, `LOCALSTACK_VAULT_USERNAME` and
  `LOCALSTACK_REPO_ROOT`, and the default home `~/.localstack`, which
  `.devcontainer/Dockerfile` also puts on `PATH`.
- Update `branding.py`, the logos and drawio file in `assets/`, and the title
  and wordmark in `applications/dash/frontend/index.html`.
- Replace the `localstack` command in the justfiles,
  `.devcontainer/bootstrap.sh`, about 50 `docs/` pages and about 40 `.okf/`
  pages. Rename `.okf/components/localstack-cli.md` with kmctl's `mv`.
  Accepted decision records keep their text and get a dated
  `## Corrections` line where they name the old CLI.
- Rename the devcontainer and its volumes `localstack-claude` and
  `localstack-cli-venv`. A new volume name starts empty, so copy `~/.claude`
  across first.

### Layer 2: the GitHub repository

GitHub redirects git URLs after a rename, but the `repository` claim in a
workflow's OIDC token takes the new name at once. So the repository rename
and the Vault apply run back to back:

- Update `vault_ci_callers`, which feeds the `repository` and `workflow_ref`
  bound claims in `deployments/infrastructure/machine_roles.tf` and the
  SeaweedFS `ci-*` roles that trust a literal `ci_repository` claim. Apply
  the infrastructure root right after the rename. Until then the
  `lab-auth-check` and `openviking-sync` workflows cannot get a Vault token.
- Change the ov-sync mapping in `deployments/applications/services.tf` (the
  `JasperHG90/localstack/` object prefix and the
  `viking://.../projects/localstack/` path). Sync again into the new prefix
  and remove the old one from OpenViking.
- Change the Go module path in `applications/ov-sync-consumer/go.mod`, its
  imports and its test keys.
- Update the `uses: JasperHG90/localstack/.github/actions/...` lines in the
  action READMEs and in the repositories onboarded to the lab. The redirect
  keeps those working until then.
- Rename the Vault roles `localstack-lab-auth-check` and
  `localstack-openviking-sync` only if the names bother anyone. Nobody outside
  the cluster sees them.

### Layer 3: left as it is

Renaming the Consul datacenter means rebuilding cluster state and
re-registering every job. Renaming the Postgres database and user means a
migration and a credential change. Renaming the Unix user, the host name and
the Grafana UIDs breaks SSH, saved links and alert links. Nobody outside the
cluster sees these names, so the AWS clash does not reach them. One line in
the docs should say they keep `localstack` on purpose.

The rename changes the project's name and its CLI's name, so the change that
builds it also carries a draft decision record.

## Open questions

- Does the repository rename ship in the same change as the CLI rename, or
  later?
- Should the CLI read the old `LOCALSTACK_*` variables as a fallback for one
  release, or is a reinstall enough for a CLI with one user?
- Do the Vault role names and the Grafana dashboard UIDs move to `homestack`,
  or stay with the rest of layer 3?
