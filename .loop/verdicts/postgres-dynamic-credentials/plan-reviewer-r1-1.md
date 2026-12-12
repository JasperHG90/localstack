---
type: verdict
title: 'Verdict: postgres-dynamic-credentials plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of postgres-dynamic-credentials: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T19:38:17+00:00'
slug: postgres-dynamic-credentials
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The technical approach holds. Spike 4 settles failure mode 4 on Bifrost 2.7.0 against a restore of the live store. Spike 3 settles the write-only chain on today's pins. I checked the provider behaviour the plan cites in the 1.26.0 source, and it is as described. Two things should change before build. First, the root placement is stated as an operator choice that was never recorded, and the alternative it was weighed against leaves out a real third option (p1). Second, the plan departs from an accepted ADR 0005 requirement without recording the change, and G2 depends on that record (p2). Neither invalidates the plan.

## Checked

- Spikes 2, 3 and 4: the READMEs, the stdout of each, the run.json of each and the spike 4 script. Spike 4 used the exact creation statements with `VALID UNTIL` and `SET ROLE`, and a CREATEROLE admin holding ADMIN OPTION on a NOLOGIN owner. It ran against the live PG18 server, with the default revocation statements, and the restored store kept the same hashes. That answers risk 1. Spike 3 answers the chain half of risk 2. Spike 2 answers the collision half.
- Provider source, resource_postgresql_role.go at v1.26.0. The update runs revokeRoles and grantRoles every time, after setRoleLogin. revokeRoles revokes every role that the role is a member of. setRolePassword returns early when `password` is empty. The password read only happens when `password` is set in state, so a Vault rotate-root of the admin password causes no drift and no update. Making `bifrost` NOLOGIN touches no memberships, because bifrost is a member of nothing and the minted users are members of it, not the reverse.
- Repo facts: applications database.tf (`local.roles` with a for_each password, role_memberships), secrets.tf (`postgres_credentials` for_each over `random_password.password`, `bifrost_db_credentials`, and the openfga/dex/otel_postgres/openviking/phoenix entries), services.tf `nomad_job.bifrost` (`detach = false`, `depends_on postgresql_database`), bifrost.hcl (bare `vault {}`, one env template, default change_mode) and config.json `config_store`. Also: the developer policy has `sys/mounts/redis` and `redis/*` grants but no postgres grants, and already has `sys/policies/acl/*` and `auth/jwt-nomad/role/*`. The admin policy has `path "*"`, so the operator can run the creds and revoke checks. Postgres is pg18. ADR numbers run to 0059, so 0060 is free. Cited OKF and docs paths exist. The deployment-layers quote is exact.
- Problems, Goals and Outcomes against the prose: they match. O4 is the only behaviour outcome and needs O2 and O3. O2 needs O1 for the mount grant. Each outcome's touches covers the prose.

## Findings

- p1: Placement is stated as settled with no record behind it. The applications-only alternative is not the only one. Policies and JWT roles have a precedent in infrastructure that is independent of the write-only chain. If the operator chooses differently, O1 and O3 change. See the claim.
- p2: The change to ADR 0005 requirement 5 is correct but goes unrecorded. The accepted record would lead the next conversion back to the failure that this plan avoids. See the claim.

## Notes

These are rollout notes for the builder, not findings.

- In step 4, `postgresql_role.role["bifrost"]` turns NOLOGIN before the job update, because the job depends on `postgresql_database`. In that window the old alloc keeps its open sessions but cannot open new ones. Existing sessions survive, so this costs no extra restart.
- The new jobspec must depend on the JWT role and the database role (by reference). Otherwise the task can try a Vault login against a role that does not exist yet, and fail a start.
- The rollback's `git revert` plus apply creates a new `random_password["bifrost"]` and rewrites the KV entry, which is one more template re-render and restart. It also destroys the `postgres` mount. Do this only after the reverted job is running on the static user.
- No path in the plan loses data. The `pg_dump` from step 1 is the backstop.
