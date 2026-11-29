---
type: component
title: memex, removed
description: "Deprecated and removed. memex's Nomad job was commented out on 2026-09-04 to give the Jetson to embark, and memex-removal (ADR 0036) then deleted every memex resource from both Terraform roots and destroyed its Postgres database, OIDC client, groups, KV secrets, Bifrost key and memex_data volume. Kept as the history of how its two OIDC trust paths were wired."
tags: [memex, oidc, vault, nomad, workload-identity, postgres, history]
status: deprecated
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: app-database
    resource: deployments/applications/database.tf
  - id: infra-oidc
    resource: deployments/infrastructure/oidc.tf
  - id: infra-identity
    resource: deployments/infrastructure/identity.tf
  - id: infra-services
    resource: deployments/infrastructure/services.tf
---

# memex, removed

**Deprecated and removed** ([ADR 0036](/decisions/0036-remove-memex.md)).
memex was a memory server Hermes called before it moved to OpenViking
([Hermes](/components/hermes.md)). `db51630` (2026-09-04) commented out its
Nomad job to free jetson-orin-nano for embark, because memex's ~6.5 GB did not
fit beside embark's models. It never came back. On 2026-11-29 the operator
declared it deprecated, and `memex-removal` deleted it from both Terraform
roots.

**What remains.** Nothing on the cluster once both roots are applied. The
applies destroy the `memex` database and role, the KV secrets under
`default/memex/` and `default/postgres/memex`, the two API keys,
`bifrost_virtual_key.memex`, the OIDC client with its `memex-human` key and
assignment, the groups `app-memex-admins` and `app-memex-readers`, and the
`memex_data` volume with its directory on the Jetson. The nightly `pg_dumpall`
dumps in GCS hold the database until they age out ([GCS
backups](/components/gcs-backups.md)). Its MinIO bucket was never carried over
to SeaweedFS and went with the `minio_data` volume
([MinIO](/components/minio.md)).

Everything below is history.

## Two OIDC trust paths, as they were

memex trusted two issuers and picked one by the token's `iss`, both in
`deployments/applications/services/memex/auth_oidc.json`.

**Workloads (R5).** The issuer was Nomad's, the audience the literal
`memex`, and grants were keyed on `nomad_job_id`. memex fetched Nomad's JWKS
itself, so it was the first verifier that was not Vault. How Nomad came to
publish a discovery document is
[Nomad's OIDC discovery document](/components/nomad-oidc-discovery.md).

**Humans (R6).** The issuer was Vault's `lab` provider, and the audience was
the memex CLIENT ID. Vault signs only the ID token, so the memex client sent
the ID token (`credential: id_token`, memex 1.2.0 and later). The client had
its own key, `memex-human` (7-day rotation, 30-day verification), for a
30-day session. What that taught every later relying party is
`docs/explanation/vault-oidc-tokens.md`.

## What bit people

- **A rotation ended no token.** Rotating `memex-human` left the old public
  key published for its verification TTL. Dropping the client from
  `local.oidc_provider_client_ids` was the lever that worked, because memex
  was the key's only client.
- **A typo widened a grant.** memex ignored unknown keys in a grant rule, and
  a rule without `vault_ids` covered every vault, so a shape-check output
  refused any key outside the known set.
- **A firewall rule outlived the job.** memex's LAN-wide rule on port 8000
  stayed on the Jetson a fortnight after the job stopped, and widened
  embark's narrower rules on the same port
  ([the host firewall](/components/host-firewall.md)).

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- commit `db51630`
- loop ticket `R5-rollout-memex-oidc-auth` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `R6-rollout-memex-human-oidc` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `memex-removal` (its plan and verdicts are under `.loop/`)
