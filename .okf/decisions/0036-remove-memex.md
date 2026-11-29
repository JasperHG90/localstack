---
type: decision
title: "ADR 0036: Remove memex"
description: "memex was deprecated with its job off the cluster since 2026-09-04, so both Terraform roots drop every memex resource and the apply destroys its database, OIDC client, groups, KV secrets, Bifrost key and memex_data volume. Keeping the data by dropping it from state was rejected."
tags: [adr, decision, memex, postgres, oidc, vault, terraform]
generated:
  by: process:kmctl/0.18.0
  at: 2026-11-29T18:48:14Z
status: stable
sources:
  - resource: "deployments/applications/services.tf"
  - resource: "deployments/applications/secrets.tf"
  - resource: "deployments/applications/database.tf"
  - resource: "deployments/infrastructure/oidc.tf"
  - resource: "deployments/infrastructure/identity.tf"
  - resource: "deployments/infrastructure/services.tf"
---

# ADR 0036: Remove memex

## Context

memex's Nomad job was commented out on 2026-09-04 (`db51630`) to give
jetson-orin-nano to embark, and it has not run since. Both Terraform roots
still declared what it would need to come back: its Postgres database, role
and `vector` extension, four KV secrets, two API keys, a Bifrost virtual key,
a Vault OIDC client with its own signing key and assignment, two app-user
groups and the `memex_data` host volume on the Jetson. Readers had to keep
asking whether memex was live, and every page that used it as an example
described a client nobody could log in to. On 2026-11-29 the operator
declared memex deprecated and asked for every trace of it to go.

## Decision

Delete memex from both roots and destroy what it held:

- The applications root drops `postgresql_database.database["memex"]`, its
  role, extension and password, the KV secrets `default/postgres/memex`,
  `default/memex/postgres`, `default/memex/auth` and `default/memex/bifrost`,
  the two `random_id` API keys, `bifrost_virtual_key.memex`, the OIDC client
  lookup and the jobspec with its `memex/` folder.
- The infrastructure root drops `vault_identity_oidc_client.memex`, its key
  `memex-human`, its assignment and allowed-client entry, the groups
  `app-memex-admins` and `app-memex-readers`, and
  `nomad_dynamic_host_volume.memex_data`. `local.app_user_groups` is left
  empty, and the app-user scaffold stays for the next consumer.
- Docs, the knowledge bundle and the tests stop naming it, apart from the
  history kept as written and [memex](/components/memex.md), now deprecated.

Rejected: keep the data by dropping the database and volume from state with
`terraform state rm` or a `removed { lifecycle { destroy = false } }` block,
and destroy them in a later ticket, as
[ADR 0018](/decisions/0018-remove-minio.md) did for MinIO's volume. The job
has not run since 2026-09-04, nothing reads its data, and the operator chose
to destroy it outright rather than carry a follow-up ticket.

## Consequences

- memex's stored memories are gone from the cluster. The only copy left is in
  the nightly `pg_dumpall` dumps in GCS, which age out under the bucket's
  180-day delete rule ([GCS backups](/components/gcs-backups.md)).
- Destroying `memex_data` deletes its directory on the Jetson.
- The apply order is fixed. The applications root goes first, because its
  `data.vault_identity_oidc_client_creds.memex` reads the client the
  infrastructure root destroys. The infrastructure root goes next. Last,
  `vault kv metadata delete` purges every version of the four KV paths,
  which a Terraform destroy only soft-deletes.
- The `lab` provider has six clients. No client uses an app-user tier.
- A comment that cited memex as a precedent in another jobspec or in the
  `nomad_acl_policy.deploy` heredoc was rewritten, so embark, dash and
  prometheus re-register once and the deploy policy is rewritten once, with
  no change to what they do.
