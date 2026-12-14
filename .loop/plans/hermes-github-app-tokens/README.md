---
type: plan
title: 'Plan: hermes-github-app-tokens'
description: Replace hermes's classic GitHub PAT with hourly GitHub App installation tokens that Vault mints.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:33:55+00:00'
slug: hermes-github-app-tokens
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# hermes-github-app-tokens

<!-- This template was registered in planning. To capture an idea as a stub
instead (intent for later, promoted by the operator), write the plan with
`status: draft` in its front matter before the ticket_register tool runs.
A hand-written plan's front matter needs type: plan, title, description and
slug; the ticket_register tool fills in generated. Optional: epic, depends_on,
priority, status, strictness and blocking. -->

Relayed from: none
<!-- When this ticket carries a finding raised while building another ticket,
replace "none" with that ticket's slug and the finding, in one line (ADR 0001). -->

## Intent

Hermes stops holding the operator's classic GitHub PAT and uses installation
tokens from a GitHub App instead. The operator owns the App and installs it on
the personal account only (all repositories) with contents, pull_requests,
actions and issues read-write and metadata read; administration and
workflows:write stay off. Vault mints the tokens through the plugin
martinbaillie/vault-plugin-secrets-github (v2.4.0), one per read, each
expiring after 1 hour, so they rotate with no schedule.

Today the token arrives from KV `default/hermes/github` (field `pat`) at
`deployments/applications/services/hermes.hcl:222` (prestart `config` task,
copied to the data volume's `.env`) and `deployments/applications/services/hermes.hcl:388`
(env for the `hermes` task, also as `GH_TOKEN`). The path is set at
`deployments/applications/services.tf:272`. Hermes reads it through the
`nomad-workloads` templated KV grant
(`bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2:1`),
which its job role `hermes` carries
(`deployments/infrastructure/machine_roles.tf:493`). Two consumers use it:
the `github` MCP server (`deployments/applications/services/hermes/config.yaml:120`)
and `gh`/`git` in the terminal and code tools, through `env_passthrough`
(`deployments/applications/services/hermes/config.yaml:63`).

The PAT has scopes repo, workflow, write:packages, project, read:user and
user:email, and it never expires. Measured by the operator:
`GET /orgs/<org>/repos?type=private` with it returns HTTP 200 for an
organization the operator belongs to, so hermes can read an employer's
private code.

The outcome that shows it worked, run from inside the hermes alloc with the
token it holds: opening a pull request on one of the operator's personal
repositories and re-running a workflow there both succeed; `POST /user/repos`
is refused; `GET /orgs/<org>/repos?type=private` for that organization lists
no private repository; the token's `expires_at` is at most 1 hour after it was
minted; and the KV path `default/hermes/github` no longer exists.

Design settled by the spikes:

- Vault side: the plugin's permission set `github/permissionset/hermes` holds
  the five permissions and picks the installation by `installation_id`.
  The refresher role's policy grants read on `github/token/hermes` only, never the bare
  `github/token`, which mints whatever permissions the caller names
  (spike:hermes-github-app-tokens/2, spike:hermes-github-app-tokens/4).
- The GitHub policy goes on a new Vault role used only by the refresher
  task: a `jwt-nomad` role bound to job `hermes` and task
  `github-token-refresher` through the `nomad_task` claim, the same claim
  the existing roles map (`deployments/infrastructure/machine_roles.tf:219`).
  Hermes's own role, one entry in the shared OpenViking workload roles
  (`deployments/infrastructure/machine_roles.tf:493`), stays as it is and
  gains no GitHub rights. The `hermes` task does hold a Vault token today,
  for its templates, but that token cannot mint GitHub tokens.
  The permission set names the installation by `installation_id`, which O3
  prints, passed to Terraform as a variable.
- The App's private key goes to `github/config` as GitHub issues it (PKCS1
  PEM). The plugin refuses PKCS8 (spike:hermes-github-app-tokens/1).
- Hermes side: a refresher runs as its own task in the hermes job,
  `github-token-refresher`, a prestart sidecar that Nomad starts before
  hermes and restarts if it dies, on the same `python:3.13-alpine` image the
  `ov-auth-proxy` sidecar uses (`deployments/applications/services/hermes.hcl:307`).
  The existing sidecar and `ov_auth_proxy.py` stay as they are. The
  refresher reads `github/token/hermes` with its own task's Vault token and
  writes the
  GitHub token atomically to a file in the alloc's shared directory. It mints
  a new one whenever the file's token has under 20 minutes left, so the file
  always holds at least 20 minutes. A Nomad template cannot do this: every
  read is a 1-hour lease that cannot be renewed, consul-template re-fetches at
  85 to 95% of it, which leaves as little as 3 minutes, and capping the lease
  makes Vault revoke the token at GitHub when the lease ends
  (spike:hermes-github-app-tokens/6). The only Vault token that can mint
  GitHub tokens belongs to the refresher task. git reads it through a credential helper that runs
  `cat` on the file. The `github` MCP server starts as
  `sh -c 'export GITHUB_PERSONAL_ACCESS_TOKEN="$(cat FILE)"; exec npx ...'`,
  with `max_lifetime_seconds` below the token's remaining life, so hermes
  respawns it with a fresh token and the task never restarts. The token stays
  out of the data volume's `.env` (opt/data): the gateway reloads that file with override on
  every turn, so a stale copy would win (spike:hermes-github-app-tokens/5).
  The hermes image has no `gh`, and hermes strips `GH_TOKEN` from terminal
  children, so `GH_TOKEN` goes.

Out of scope: the bootstrap `GITHUB_PAT` that Podman uses to pull from ghcr.io
(`.okf/proposals/bootstrap-credential-rotation.md`,
`docs/reference/bootstrap-secrets.md`). Outside Actions, ghcr only accepts
classic PATs.

## Problems

- P1: Hermes holds a classic PAT that never expires and that reaches the private repositories of an organization the operator belongs to, and can create repositories and edit workflows
- P2: Vault cannot mint GitHub tokens: the server has no `plugin_directory` and no GitHub secrets plugin
- P3: No record or doc says how a cluster agent gets GitHub credentials, and the docs describe the hand-seeded PAT

## Goals

- G1: Hermes's GitHub credential reaches only the operator's personal repositories, with the permissions the work needs (contents, pull requests, actions, issues, metadata)
- G2: Each credential expires within an hour and is replaced without a schedule or a person
- G3: The next reader can tell how cluster agents get GitHub credentials, and why

## Outcomes

### O1: The Vault server loads the GitHub secrets plugin, pinned and registered by SHA-256
- kind: support
- goal: G2
- fixes: P2
- needs: none
- touches: `bootstrap/roles/vault_server/templates/vault.hcl.j2`, `bootstrap/roles/vault_server/tasks/main.yml`, `bootstrap/inventory/group_vars/all.yml`
- checked by: `vault plugin info secret vault-plugin-secrets-github` returns the pinned version and SHA-256 after the playbook runs, the restart and the unseal
- seen by: operator

### O2: Terraform mounts the plugin at `github/`, with no permission set yet
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `deployments/infrastructure/machine_roles.tf`
- checked by: `terraform plan` on the infrastructure root shows only the mount, and `vault secrets list` shows `github/` of type `vault-plugin-secrets-github` after apply
- seen by: operator

### O3: A tracked App manifest and a script create the App, write its private key straight into `github/config`, and print the install URL and installation id
- kind: support
- goal: G1
- fixes: P2
- needs: O2
- touches: `new:scripts/github_app_manifest.json`, `new:scripts/github_app_create.py`
- checked by: a test of the script with GitHub and Vault faked: the PKCS1 key goes only to Vault's `github/config`, never to disk or stdout; then the operator's real run and Install click, after which `vault read github/config` shows the App id
- seen by: operator

### O4: Terraform defines the permission set `hermes` for the installation, and a Vault role that only the refresher task can log in to, whose policy reads `github/token/hermes`
- kind: support
- goal: G2
- fixes: P2
- needs: O3
- touches: `deployments/infrastructure/machine_roles.tf`, `deployments/infrastructure/variables.tf`
- checked by: `terraform plan`, then a read of `github/token/hermes` with the refresher role's policy returns a token whose `permissions` equal the five listed and whose `expires_at` is at most 1 hour out, while a read of `github/token` with that policy, and a read of `github/token/hermes` with hermes's own role or another job's role, are all denied
- seen by: calling code

### O5: A refresher task in the hermes job keeps a shared file holding a GitHub token with at least 20 minutes left
- kind: support
- goal: G2
- fixes: P2
- needs: O4
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services.tf`, `new:deployments/applications/services/hermes/github_token_refresher.py`
- checked by: a test of the refresher with Vault faked (the file never holds a token with under the margin left, keeps the old token through a Vault outage, never holds the Vault token), then in the alloc: the task runs as a prestart sidecar, Nomad restarts it when killed, and the file's token has at least 15 minutes left
- seen by: calling code

### O6: Hermes's git and GitHub MCP server use the minted token, and the classic PAT is gone
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O5
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services.tf`, `deployments/applications/services/hermes/config.yaml`
- checked by: the intent's checks run inside the hermes alloc (PR and workflow re-run succeed, repo creation refused, a push under `.github/workflows` refused, the organization's private repos not listed, `expires_at` within 1 hour), a git push and an MCP call both work across a token renewal with no task restart, no GitHub token appears in the data volume's `.env` (opt/data), and the operator has revoked the PAT and deleted `default/hermes/github`
- seen by: operator

### O7: A draft decision record and the hermes and Terraform-root pages say how agents get GitHub credentials
- kind: support
- goal: G3
- fixes: P3
- needs: O6
- touches: `.okf/decisions/index.md`, `.okf/components/hermes.md`, `.okf/components/terraform-roots.md`
- checked by: `kmctl check`, and a grep showing no page still names `default/hermes/github` as live
- seen by: nobody

## Could invalidate this plan

- Hourly expiry against an env-var token. Hermes gets the token as process
   environment (`deployments/applications/services/hermes.hcl:388`, `env = true`),
   and the `github` MCP server and `gh` inherit it when they start. When Nomad
   re-renders the template it restarts the task every hour, or the token in
   the running process goes stale. The OpenViking sidecar solved the same shape
   with a file and `change_mode = "noop"` (`deployments/applications/services/hermes.hcl:285`).
   If neither the MCP server nor `gh`/`git` can read a token per call (from a
   file, a credential helper or a wrapper), the design changes, for example to
   a loopback proxy that injects the token.
   Settled by spike:hermes-github-app-tokens/5: git through a credential
   helper and the MCP server through a respawned `sh -c` wrapper both read the
   current file; a proxy is ruled out (server-github hardcodes api.github.com).
- The plugin must load in the cluster's Vault 2.0.3
   (`bootstrap/inventory/group_vars/all.yml:11`) and register by SHA-256 once
   a `plugin_directory` is added to `bootstrap/roles/vault_server/templates/vault.hcl.j2`.
   Adding it needs a Vault restart and an unseal. If the plugin does not run on
   that version or the server's architecture, there is no minting path.
   Settled by spike:hermes-github-app-tokens/4: v2.4.0 registered by SHA-256,
   mounted, took a config and a permission set, and kept them across a
   restart and unseal. It ran the arm64 binary; firebat is amd64, and the
   amd64 binary is published under the same signed SHA256SUMS.
- A role must restrict the minted token's permissions to the five listed,
   and a token from it must be refused when creating a repository and must not
   see an organization's private repositories. If the plugin cannot narrow
   permissions, or the App's installation scope leaks to organizations, the
   design does not fix P1.
   Settled on paper by spike:hermes-github-app-tokens/2 (plugin source and
   GitHub's docs). The end-to-end checks wait for the real App and sit in O6.
- How long the token in hermes's file still has to live. A read of
   `github/token/hermes` is a 1-hour lease that cannot be renewed. If a Nomad
   template renders it, consul-template re-fetches at 85 to 95% of the lease,
   so the file can hold a token with 3 minutes left, and a failed re-fetch
   leaves an expiring one. Capping the lease on the mount makes it worse:
   Vault revokes the token at GitHub when the lease ends.
   Shown real by spike:hermes-github-app-tokens/6 (lease 3600 s,
   `renewable=false`, revoke at the cap measured against a fake GitHub API).
   The plan now uses a refresher sidecar task that renews at 20 minutes
   left, and leaves the mount's lease settings at their defaults.
   Settled by spike:hermes-github-app-tokens/8 at scaled timings: the file
   never held under the margin, kept the previous token through two Vault
   outages, recovered within 3 s, and never held the Vault token. The build
   copies its stdlib refresher.
