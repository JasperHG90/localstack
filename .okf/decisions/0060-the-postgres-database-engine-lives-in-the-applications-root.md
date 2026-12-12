---
type: decision
title: "ADR 0060: The Postgres database engine lives in the applications root"
description: "Vault's Postgres engine, its admin role and its database roles live in the applications root, and per-job policies and JWT roles stay in infrastructure."
tags: [decision, postgres, vault, terraform, workload-identity]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-12T19:47:49Z
status: draft
sources:
  - resource: "deployments/applications/database.tf"
  - resource: "deployments/applications/secrets.tf"
  - resource: "deployments/infrastructure/machine_roles.tf"
related:
  - /decisions/0005-postgres-credentials-come-from-vaults-database-engine.md
  - /decisions/0006-each-converted-job-gets-its-own-vault-jwt-role.md
  - /proposals/postgres-dynamic-credentials.md
---

# ADR 0060: The Postgres database engine lives in the applications root

## Context

ADR 0005 chose Vault's database engine for short-lived Postgres users, and
Bifrost is its first job. The engine logs in as its own admin role,
`vault-dbengine-admin`, which only the applications root's `postgresql`
provider can create. The write-only chain that keeps the
admin's password out of Terraform state must write the role, its KV copy and
the Vault connection in one apply, from one ephemeral value. The deployment
layers say the applications root owns no Vault mount.

### Who this affects

The operator, who applies both roots, and anyone who moves another job off a
static Postgres password.

## Decision

The applications root holds the engine: the `postgres` mount, its connection,
the admin role with its KV copy, and one Vault database role per job.
Infrastructure keeps each job's policy and JWT role, beside the Redis
engine's. This is the smallest break of the boundary the chain allows.
Keeping every Vault object in infrastructure would split the chain
across two roots: the connection could not verify on a first apply, and every
rotation would need both roots in order. Putting the policies and JWT roles in
applications too, the operator's first choice on 2026-11-19, breaks the
boundary for objects that do not need it.

- Each job **MUST** appear in `local.postgres_dynamic_consumers` in both roots.
  A test fails when the two lists differ.
- The admin role **MUST NOT** name `roles`, and **MUST** ignore changes to
  them. Each owner role comes from a `postgresql_grant_role` with
  `with_admin_option = true`. This replaces ADR 0005's point 5.
- The admin role **MUST NOT** be changed in place while a lease is live. Its
  password **SHOULD** be rotated with `vault write -f
  postgres/rotate-root/postgres`, not by bumping the write-only version.
- Each database role **MUST** put the minted user `IN ROLE` its owner and run
  `ALTER ROLE ... SET ROLE` to it.

## Consequences

### What becomes easier

- Moving the next job is one entry in each root's list, plus its jobspec.
- No state file holds the admin password.

### What becomes harder

- Infrastructure applies first, or the job cannot log in to Vault.
- `cyrilgdn/postgresql` 1.26.0 revokes every membership on any role update
  and grants back only `roles`, without admin option. The admin is a member of
  each user it creates, so an update would leave Vault unable to drop them.
  Rotating through Vault leaves the KV copy stale until someone deletes it.

### Risks we accept

- The applications root now owns a Vault mount, against the layer table's
  rule, so a reader could look for the engine in the wrong root.
- A `NOLOGIN` owner keeps its old password hash, since the provider ignores an
  emptied `password`. The rollout runs `ALTER ROLE <owner> PASSWORD NULL`.

## Revisit when

- The infrastructure root gains a `postgresql` provider, so it could create
  the admin role itself.
- A provider release stops revoking memberships on every role update.
