---
type: eval
title: 'Eval: postgres-dynamic-credentials'
description: 'Definition of done for postgres-dynamic-credentials: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:41:07+00:00'
slug: postgres-dynamic-credentials
signoff:
  signer: delegated:jasperginn@gmail.com/postgres-dynamic-credentials-driver
  hash: 1646b3c7f7b144b4ecb4c4da89161d2118f39f713c2c6993e02507f01ce008b0
  at: '2026-12-12T19:41:07+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: deployments/applications/database.tf mounts a `database` engine at `postgres` whose one connection authenticates as role `vault-dbengine-admin` (LOGIN, CREATEROLE) through the write-only chain: an ephemeral random_password feeds password_wo on the role, on the connection and data_json_wo on a disable_read KV copy at default/postgres/vault-dbengine-admin, all under one version local; the admin role names no `roles`, ignores changes to them, and gets each owner role from a postgresql_grant_role with with_admin_option = true
  Fails when: the mount is not at postgres, the connection or admin role carries a plain `password`, a random_password resource feeds the admin, disable_read is not true, the admin role sets roles or does not ignore them, or an owner in local.postgres_dynamic_consumers has no admin-option grant
- r2: every entry of local.postgres_dynamic_consumers gets one vault_database_secret_backend_role whose creation_statements create the user with LOGIN, a password, VALID UNTIL the expiration and IN ROLE its owner, then ALTER ROLE ... SET ROLE its owner, with default_ttl 3600 and max_ttl 2592000
  Fails when: a consumer has no role, a role lacks the IN ROLE or SET ROLE statement for its owner, or the TTLs differ
- r3: an owner role named in local.postgres_dynamic_consumers is NOLOGIN with no random_password, so it has no human copy under default/postgres/, and no Terraform resource writes default/bifrost/db
  Fails when: the bifrost role can log in, still gets a random_password, or any .tf in deployments/applications still names default/bifrost/db
- r4: deployments/infrastructure/machine_roles.tf gives each job in its local.postgres_dynamic_consumers one vault_policy granting only read on postgres/creds/<job> and one jwt-nomad role postgres-<job> bound to nomad_namespace default and nomad_job_id <job>, with token_policies nomad-workloads plus that policy, claim_mappings mirroring the shared role, token_period 1800 and token_explicit_max_ttl 0; the infrastructure and applications consumer lists name the same jobs
  Fails when: the policy grants any other path or capability, the JWT role binds another job or namespace, drops nomad-workloads, differs in claim_mappings or token lifetime, or the two roots' consumer lists differ
- r5: the bifrost jobspec logs in to Vault with the role postgres-bifrost that services.tf passes and renders PG_USER and PG_PASSWORD from .Data.username and .Data.password of the creds path services.tf builds from the engine mount and database role, in a template with no change_mode other than restart
  Fails when: bifrost.hcl has no vault role, reads PG_USER or PG_PASSWORD from KV, sets a non-restart change_mode on that template, or services.tf builds the creds path from literals instead of the engine mount and database role
- r6: the developer policy in deployments/infrastructure/identity.tf grants create, read, update and delete on exactly sys/mounts/postgres, postgres/config/* and postgres/roles/*
  Fails when: one of the three paths is missing or carries other capabilities
- r7 (judgment): the knowledge bundle says the Postgres engine is built: a draft decision record (kmctl new, status draft) records that the engine (mount, connection, admin role, its KV copy, database roles) lives in the applications root as an exception to deployment-layers while per-job policies and JWT roles stay in infrastructure, with the alternatives rejected, and requires that the admin role name no roles, ignore them and never be updated in place while a lease is live; ADR 0005 gets a dated Corrections line pointing to it; deployment-layers.md names the exception in its owns table and Depicts; postgres.md, bifrost.md, vault-secrets-engines.md, terraform-roots.md, the proposal, workload-identity.md and summary.md say Bifrost uses a leased user and how to roll back to a static password
  Fails when: any of those pages still says Bifrost reads default/bifrost/db or that no Postgres engine exists, the record is not a draft, or the rollback steps are missing
- r8 (judgment): live, after the applies: Bifrost's alloc is healthy on a v-* user under role postgres-bifrost; its virtual key, provider and key counts match the pre-cutover pg_dump; scripts/bifrost_smoke.py passes and a chat completion through Bifrost answers; a lease minted from postgres/creds/bifrost and revoked leaves 0 pg_roles rows and its fresh login refused; the old bifrost password is refused; vault kv get secret/default/bifrost/db is not found; no object in the bifrost database is owned by a v-* role; a second terraform plan of the targeted resources shows no changes with a lease live
  Fails when: any of those checks fails or was not run
