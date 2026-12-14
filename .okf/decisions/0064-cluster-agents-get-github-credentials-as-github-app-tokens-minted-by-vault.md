---
type: decision
title: "ADR 0064: Cluster agents get GitHub credentials as GitHub App tokens minted by Vault"
description: "Cluster agents reach GitHub with hourly installation tokens of an App the operator owns, minted by Vault, never with a personal access token."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-14T15:11:50Z
status: draft
sources:
  - resource: "deployments/infrastructure/machine_roles.tf"
  - resource: "deployments/applications/services/hermes/github_token_refresher.py"
  - resource: "scripts/github_app_create.py"
  - resource: "bootstrap/roles/vault_server/tasks/main.yml"
related:
  - /components/hermes.md
  - /practices/terraform-write-only-credentials.md
---

# ADR 0064: Cluster agents get GitHub credentials as GitHub App tokens minted by Vault

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

Hermes reached GitHub with the operator's classic personal access token. It
had the `repo` and `workflow` scopes and never expired. It also read the
private repositories of an organization the operator belongs to, so one
leaked token exposed an employer's code. Classic tokens cannot be scoped to
one account, and fine-grained ones still need a person to create and renew
them. GitHub has no API for either.

### Who this affects

The operator, who owns the App and clicks Create and Install once. Anyone
who gives another cluster agent GitHub access.

## Decision

A cluster agent gets GitHub access through a GitHub App the operator owns,
installed on the personal account only. Vault mints its installation tokens
with vault-plugin-secrets-github, one per read, each living one hour. A token
that expires on its own and can reach only one account removes both faults
of the old token. A fine-grained token was rejected because a person must
renew it. A Nomad template rendering the Vault read was rejected because
the lease cannot be renewed and the template re-reads it with as little as
3 minutes left.

- An agent **MUST NOT** hold a personal access token for GitHub.
- A Vault policy **MUST** grant only a named set, `github/token/<set>`, and
  **MUST NOT** grant the bare `github/token`, which mints whatever
  permissions the caller names.
- A permission set **MUST NOT** include `administration` or `workflows`
  unless a decision says why the agent needs it.
- The role that can mint **MUST** bind on the task that mints
  (`nomad_task`), not just the job.
- The App's private key **MUST** go straight to Vault's `github/config`,
  never to disk or Terraform state.
- The `github/` mount **MUST** keep its default lease settings: a capped
  lease makes Vault revoke the token at GitHub early.
- An agent **SHOULD** read the token from a file a refresher keeps fresh,
  not from its process environment.

## Consequences

### What becomes easier

- Tokens rotate every hour with no schedule and no person.
- The App cannot create repositories or reach any organization.
- A new agent needs one permission set, one policy and one role.

### What becomes harder

- Vault runs an external plugin. Its binary and SHA-256 are pinned in two
  places, Ansible and Terraform, and move together.
- Each consumer needs a refresher task and a way to read a file per call.
- Creating the App needs the operator's browser.

### Risks we accept

- A Vault outage longer than 20 minutes leaves the agent with an expired
  token until Vault returns.
- The plugin is maintained by one person outside HashiCorp.

## Revisit when

- GitHub offers an API to create fine-grained tokens, or Vault ships a
  built-in GitHub engine.
- The plugin stops getting releases for a Vault version the cluster needs.
