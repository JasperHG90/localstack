---
description: "The lab-auth, openviking-sync and agentgateway-agent actions: their inputs, outputs, what they export and what the calling job must set."
stale_after: 2027-02-15
sources:
  - resource: .github/actions/lab-auth/action.yml
  - resource: .github/workflows/lab-auth-check.yaml
  - resource: deployments/infrastructure/machine_roles.tf
  - resource: deployments/infrastructure/variables.tf
  - resource: .github/actions/openviking-sync/action.yml
  - resource: .github/actions/openviking-sync/sync.py
  - resource: .github/workflows/openviking-sync.yaml
  - resource: deployments/infrastructure/oidc.tf
  - resource: deployments/infrastructure/services.tf
  - resource: .github/actions/agentgateway-agent/action.yml
  - resource: .github/workflows/claude-ollama.yaml
  - resource: deployments/applications/variables.tf
---

# GitHub Actions

## Summary

`lab-auth` is a composite action in this repository,
`.github/actions/lab-auth`. A job that calls it joins the lab tailnet as an
ephemeral `tag:ci` node and, when it names a `vault-role`, holds a Vault token
that expires within minutes. Call it by commit SHA:

```yaml
uses: JasperHG90/localstack/.github/actions/lab-auth@<commit-sha>
```

How to set a repository up for it is
[How to authenticate a GitHub workflow to the lab](../how-to/authenticate-a-github-workflow-to-the-lab.md).

## Details

### Inputs

| Input | Required | Default | What it sets |
| --- | --- | --- | --- |
| `vault-role` | no | empty: join the tailnet only, no Vault login | Vault role on the `jwt-github` mount, a key of `var.vault_ci_callers` |
| `vault-addr` | no | `https://vault.lab.orangecluster.nl` | Vault address the login goes to, exported as `VAULT_ADDR` |
| `vault-mount` | no | `jwt-github` | Path of Vault's JWT auth mount for GitHub tokens |
| `tags` | no | `tag:ci` | Tailscale tags the runner joins with |
| `tailscale-client-id` | no | empty: picked from the job's OIDC subject | Client ID of a Tailscale federated identity |
| `tailscale-audience` | no | empty: `api.tailscale.com/<client ID>` | Audience that federated identity expects |

### Tailscale identities

With `tailscale-client-id` empty, the action reads the `sub` of the job's
GitHub OIDC token and picks one of two federated identities:

| Subject starts with | Repositories | Client ID |
| --- | --- | --- |
| `repo:JasperHG90@8079803/` | created after 2026-07-15 | `T4Y1pq366F11CNTRL-kysCUqvnvH11CNTRL` |
| anything else, such as `repo:JasperHG90/` | created before 2026-07-15 | `T4Y1pq366F11CNTRL-kcbC29ubym11CNTRL` |

The client IDs and audiences are not secrets. Tailscale accepts them only with
a GitHub-signed token whose subject matches the identity.

### Outputs and environment

| Output | Environment variable | Value |
| --- | --- | --- |
| `vault-addr` | `VAULT_ADDR` | The `vault-addr` input |
| `vault-token` | `VAULT_TOKEN` | A Vault token, masked in the log |

Both variables are written to `$GITHUB_ENV`, so every later step in the job
sees them. With `vault-role` empty the login step is skipped: neither variable
is set and `vault-token` is empty.

### What the calling job must set

| Setting | Value | Why |
| --- | --- | --- |
| `permissions` | `id-token: write` | The action requests the job's GitHub OIDC token to pick and use a Tailscale identity, and, when `vault-role` is set, again with audience `vault.io` for Vault |
| `environment` | `lab` | The federated identity's subject and the Vault role both require it. A caller that runs on more than one branch needs the Environment's deployment branches left unrestricted, or GitHub refuses the job before the action runs |
| trigger | not `pull_request` or `pull_request_target` | A fork's code would run with the job's OIDC token. `cli/tests/test_lab_auth_action.py` fails on it in this repository |
| `timeout-minutes` | any | The same test requires one in this repository |

### The Vault role a caller gets

One `vault_jwt_auth_backend_role` per entry in `var.vault_ci_callers`, in
`deployments/infrastructure/machine_roles.tf`:

| Field | Value |
| --- | --- |
| `bound_audiences` | `["vault.io"]` |
| `bound_claims` (exact match) | `repository`, `ref`, `environment`, and `workflow_ref` = `<repository>/.github/workflows/<workflow>@<ref>` |
| `bound_claims` (glob, `any_ref` callers) | `repository`, `environment`, and `workflow_ref` = `<repository>/.github/workflows/<workflow>@refs/*`; no `ref` |
| `user_claim` | `repository` |
| `token_ttl`, `token_max_ttl` | 300 and 600 seconds |
| `token_policies` | `default`, plus `ci-ov-sync-<key>` when `ov_sync` is true and `agentgateway-<key>` when `agentgateway` is true |

A `var.vault_ci_callers` entry has these fields:

| Field | Example |
| --- | --- |
| `repository` | `JasperHG90/localstack` |
| `ref` | `refs/heads/main`; leave it out when `any_ref` is true |
| `any_ref` | optional, default `false`; `true` replaces `ref` and accepts the workflow file on any ref |
| `environment` | `lab` |
| `workflow` | `lab-auth-check.yaml`, a file name under `.github/workflows/` |
| `ov_sync` | optional, default `false`; `true` lets the caller use openviking-sync |
| `agentgateway` | optional, default `false`; `true` lets the caller get an agentgateway token through agentgateway-agent |

Each caller sets exactly one of `ref` and `any_ref`; Terraform refuses the
variable otherwise.

#### kmctl's knowledge audit

`kmctl-knowledge-audit` is an `any_ref` caller: `JasperHG90/kmctl`,
Environment `lab`, `knowledge-audit.yml`. Its audit runs on pull request
refs, `main` and branches, so it cannot bind one ref. Its role carries only
the `default` policy. It stays because kmctl's workflow still passes it as
`vault-role`, and lab-auth fails the job if Vault refuses the role. The
tailnet join does not depend on it. kmctl's `previous` job refuses a
pull request from a fork before the audit job runs.

### What the runner reaches

The tailnet policy lets `tag:ci` reach `192.168.2.30` on TCP 443, the HAProxy
edge, and nothing else. Every lab name resolves to that address, so
`https://vault.lab.orangecluster.nl`,
`https://openviking-api.lab.orangecluster.nl` and
`https://s3.lab.orangecluster.nl` answer. The routes behind each name are in
[Edge routes](edge-routes.md).

### Tailnet-only callers

A caller that needs the edge but no Vault token leaves `vault-role` empty. It
needs no `var.vault_ci_callers` entry, so it is bound to no branch, and any
same-repository branch whose job runs in the `lab` Environment joins. Its
credential for the service it calls is a GitHub secret.

kmctl's knowledge audit calls agentgateway at
`https://agentgateway.lab.orangecluster.nl/v1` with the `kmctl-ci` virtual key,
held in its `AUDIT_API_KEY` GitHub secret. The key is an entry in
`agentgateway_virtual_keys` in `deployments/applications/variables.tf`, and its
value is in Vault at `default/agentgateway/keys/kmctl-ci`. It allows only
`deepseek-v4.1-flash`, `gemma4:31b` and `inkling-2-small` on Ollama, named with the
`ollama/` prefix. The workflow in the kmctl repository has to use this key and
address: the old Bifrost ones stop working with the switch.
kmctl's audit still passes a `vault-role`, so it is not a tailnet-only
caller, but the key stays in the GitHub secret. The steps for any repository
are in
[How to give a client an agentgateway key](../how-to/give-a-client-an-agentgateway-key.md).

### lab-auth-check

`.github/workflows/lab-auth-check.yaml` runs on `workflow_dispatch` only. It
calls the action, looks up its own Vault token, checks the three names above
answer, and checks that `192.168.2.30:22`, `192.168.2.30:8200`,
`192.168.2.50:1933`, `192.168.2.29:8333` and firebat's tailnet address on 8200
time out. It prints one PASS or FAIL row per check and fails on any FAIL.

## openviking-sync

`.github/actions/openviking-sync` mirrors git-tracked folders into the calling
repository's own `<owner>/<repo>/` prefix of the `ov-sync` bucket, where
`ov-sync-consumer` picks them up. A job runs it after `lab-auth`, whose
`VAULT_ADDR` and `VAULT_TOKEN` it needs. How to set a repository up is
[How to sync repository folders to the ov-sync bucket](../how-to/sync-repository-folders-to-the-ov-sync-bucket.md).

### openviking-sync inputs

| Input | Required | Default | What it sets |
| --- | --- | --- | --- |
| `folders` | no | `docs` and `.okf` | Repo-relative folders to sync, separated by spaces or newlines |
| `bucket` | no | `ov-sync` | The shared bucket |
| `s3-endpoint` | no | `https://s3.lab.orangecluster.nl` | SeaweedFS's S3 and STS endpoint |
| `credential-role` | no | empty: `ci-<the Vault role lab-auth logged in with>` | Name of both the Vault identity-token role and the SeaweedFS role |
| `push-manifest` | no | `false` | `true` writes a push manifest after a run that changed `.okf/` Markdown, which ov-sync-consumer turns into OpenViking memory sessions |

The action has no outputs and exports nothing to `$GITHUB_ENV`. Its S3
credentials exist only inside its own step.

### What a run does

| Step | Detail |
| --- | --- |
| Check | Fails unless `VAULT_ADDR` and `VAULT_TOKEN` are set |
| Token | Reads `identity/oidc/token/<credential-role>` from Vault: audience `seaweedfs`, a literal `ci_repository` claim, 15 minutes |
| Credentials | `AssumeRoleWithWebIdentity` at `s3-endpoint` for `arn:aws:iam::role/<credential-role>`; the three values are masked |
| Manifest | Reads `<owner>/<repo>/_state/manifest.json`, a JSON map of repo-relative path to sha256. A missing one (`NoSuchKey`) is empty |
| Upload | Every git-tracked file under `folders` whose sha256 differs, to `<owner>/<repo>/<path>` |
| Delete | Every manifest path no longer tracked |
| Push manifest | With `push-manifest: "true"`, after the uploads and deletes: `<owner>/<repo>/_state/pushes/<sha>.json`, holding the commit subject and each uploaded or deleted `.okf/**/*.md` file other than `index.md`, with its whole text when new, a unified diff against the bucket's old copy when changed, or only its path when deleted. Written only when it lists a file |
| Write | The manifest as the bucket now stands: after every batch of 100 uploads (one `aws s3 cp --recursive` process each), so a run the job timeout kills resumes where it stopped, and at the end when something changed. A failed upload keeps its old entry, a failed delete keeps its entry |
| Exit | Non-zero if any upload, delete, the push manifest or the final manifest write failed. A failed write after a batch is reported and does not fail the run |

### What an ov_sync caller gets

| Piece | Name | Scope |
| --- | --- | --- |
| Vault identity-token role | `ci-<key>` | key `identity-tokens`, `client_id` `seaweedfs`, TTL 900 seconds |
| Vault policy | `ci-ov-sync-<key>` | `read` on `identity/oidc/token/ci-<key>` only |
| SeaweedFS role | `ci-<key>` | trusts provider `vault` when `oidc:ci_repository` equals the repository |
| SeaweedFS policy | `ci-<key>` | `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` on `arn:aws:s3:::ov-sync/<owner>/<repo>/*` |

The SeaweedFS `vault` provider's issuer is
`https://vault.lab.orangecluster.nl/v1/identity/oidc`.

### openviking-sync workflow

`.github/workflows/openviking-sync.yaml` runs on a push to `main` that
touches `docs/` or `.okf/`, and on `workflow_dispatch`. It logs in as
`localstack-openviking-sync`, syncs both folders and writes a push manifest. Its concurrency group,
`openviking-sync`, runs one at a time and never cancels a running one. A
newer queued run replaces an older queued one.
`cli/tests/test_openviking_sync_action.py` fails if it gains a
`pull_request` trigger or loses its environment, permissions, timeout or
one-at-a-time concurrency.

## agentgateway-agent

`.github/actions/agentgateway-agent` points an AI agent in the job at
[agentgateway](llm-gateway.md) with a Vault token that names the caller and one
session id per run, so its model calls show in OpenObserve under the caller's
name. A job runs it after `lab-auth` with a `vault-role` whose caller sets
`agentgateway`. How to set a workflow up is
[How to trace an AI agent in a GitHub workflow](../how-to/trace-an-ai-agent-in-a-github-workflow.md).

### agentgateway-agent inputs

| Input | Required | Default | What it sets |
| --- | --- | --- | --- |
| `caller` | no | empty: the Vault role lab-auth logged in with | The `vault_ci_callers` key to get a token for |
| `model` | no | empty: no model set | A model the caller may use, with its provider prefix, such as `ollama/deepseek-v4.1-flash` |
| `session-id` | no | empty: `github-<run id>-<run attempt>` | The session OpenObserve groups the run's calls under |
| `gateway-url` | no | `https://agentgateway.lab.orangecluster.nl` | The gateway's address |

Its one output, `session-id`, is the session the run's calls carry.

### What agentgateway-agent exports

It reads a token from `identity/oidc/token/agentgateway-<caller>`, masks it,
and writes these to `$GITHUB_ENV`, so every later step sees them:

| Variable | Value |
| --- | --- |
| `AGENTGATEWAY_TOKEN`, `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` | The token, valid for one hour. claude-code-action refuses to start without `ANTHROPIC_API_KEY` |
| `ANTHROPIC_BASE_URL` | `<gateway-url>/anthropic` |
| `AGENTGATEWAY_SESSION_ID` | The session id |
| `ANTHROPIC_CUSTOM_HEADERS` | Any header lines already set, then `x-session-id: <session id>`, replacing an older line for that header |
| `ANTHROPIC_MODEL`, `ANTHROPIC_DEFAULT_HAIKU_MODEL`, `ANTHROPIC_SMALL_FAST_MODEL` | The `model` input, only when it is set |

It fails unless `VAULT_ADDR` and `VAULT_TOKEN` are set, and when Vault refuses
the token.

### What an agentgateway caller gets

| Piece | Name | Scope |
| --- | --- | --- |
| Vault token role | `agentgateway-<key>` | one-hour tokens whose `gateway_caller` is the key |
| Vault policy | `agentgateway-<key>` | `read` on that role's token path only |
| Models | `agentgateway_callers` in `deployments/applications/variables.tf` | the models its entry names |

The key's name is the agent OpenObserve shows.

### Claude Code workflow

`.github/workflows/claude-ollama.yaml` runs Claude Code through agentgateway as
`localstack-claude`, an `any_ref` caller, with `ollama/deepseek-v4.1-flash`. It runs on
`workflow_dispatch`, on an opened issue, and on an `@claude` comment on an
issue or a pull request. It has no `pull_request` trigger, so a pull request
gets a review from an `@claude` comment.
