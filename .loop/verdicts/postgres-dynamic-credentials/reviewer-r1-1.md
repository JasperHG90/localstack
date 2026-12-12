---
type: verdict
title: 'Verdict: postgres-dynamic-credentials reviewer round 1'
description: 'reviewer verdict for round 1 of postgres-dynamic-credentials: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T20:03:44+00:00'
slug: postgres-dynamic-credentials
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change is correct and live. Bifrost runs healthy on a Vault-minted user, the static path is gone, and a targeted plan with a lease live shows no changes. The admin-role design is right for cyrilgdn/postgresql 1.26.0. All four findings are non-blocking. One eval row (r3) can pass when its behavior is broken, the rollback runbook will stop working after a few more Bifrost job versions, one knowledge page is stale, and two lines are a nit.

## Checked

- Gates: I ran `gate_stamp postgres-dynamic-credentials` and it came back green, fingerprint 377048050f2f. pre_commit exit 0 (this includes kmctl check). cli_tests exit 0. Rows r1 to r6 passed with 7, 2, 2, 4, 4 and 3 tests.
- Diff: I read every changed file in full: database.tf, secrets.tf, services.tf, bifrost.hcl, identity.tf, machine_roles.tf, both tests, ADR 0060, the ADR 0005 Corrections line and every .okf and docs hunk. Scope matches the plan. The components and decisions indexes changed only as generated.
- Provider claim, read in the 1.26.0 source:
  - `resourcePostgreSQLRoleUpdate` always calls `revokeRoles`, which revokes every membership where member = the role, then `grantRoles` from `roles`, without ADMIN OPTION. With `ignore_changes = [roles]`, an update would grant back the stale state set, still without admin option. So "never update in place" and "no roles plus ignore" are both needed, and the comment is accurate.
  - `postgresql_grant_role` create revokes and grants only its own pair.
  - `setRolePassword` skips the write unless `password_wo_version` changes.
  - I fetched vault provider 5.3.0 `resource_database_secret_backend_connection.go`. It sends the password only when the resource is new or the password or wo-version changes. So adding the next consumer, which changes `allowed_roles`, will not push a fresh ephemeral password, and the documented rotate-root path stays safe.
- The conditional `password = contains(...) ? null : random_password.password[each.key].result`: HCL keeps diagnostics only from the branch it picks, and the condition is always known. The missing-key index on owner keys therefore never errors, and the live apply and plan confirm it.
- Eval rows: for each row I compared the test's assertions with its fails_when.
  - r1, r2, r4, r5 and r6 assert their negatives: no plain password, no resource random_password for the admin, exact path and capability lists, exact bound_claims, claim_mappings compared to redis_cache, and change_mode only empty or restart.
  - r3: in a scratch copy I swapped bifrost for dex in both consumer lists and ran `-k static`. It reported 2 passed (f1).
- Live checks, all read-only:
  - Bifrost is on job v27 and running. /health returns 200.
  - `postgres/config/postgres` has username vault-dbengine-admin, allowed_roles [bifrost] and verify_connection true. `postgres/roles/bifrost` has TTLs 3600 and 2592000 and both statements.
  - `secret/default/bifrost/db` and the metadata for `default/postgres/bifrost` both return not found (exit 2).
  - In SQL, role bifrost has rolcanlogin false and a null password. vault-dbengine-admin holds admin_option on bifrost and on the live v-jwt-noma-bifrost user. 0 objects in the bifrost database are owned by v-* roles. Bifrost's 4 sessions all run as the minted user.
  - `terraform plan` of the applications root, targeted at the admin role, the grant, role["bifrost"], the connection, the database role, the mount, the KV copy and nomad_job.bifrost, returned "No changes" with exit 0.
  - I accept the implementer's evidence for the revoke test, the smoke test, the chat completion and the state scan, from live-verification.md. I did not mint or revoke anything.
- Rollback steps: steps 1 to 3 work today. The pre-cutover job used `vault {}`, whose nomad-workloads role reads default/bifrost/*. Step 4 (git revert and apply) is safe once the reverted alloc's token has been revoked, because that drops the minted user. Step 3 has a shelf life (f2).
- Comments: they record reasons, constraints and measurements, and the section labels group sibling declarations. All meet minimal-comments.

## Findings

- f1 (test-mismatch, non-blocking): row r3's fails_when says "the bifrost role can log in, still gets a random_password". Its command only checks the generic `!contains(...)` expressions, so it cannot catch bifrost leaving the owner set. Fix: assert `"bifrost" in _consumers().values()` (or that bifrost is in `local.postgres_dynamic_owners`) inside a `static` test.
- f2 (docs, non-blocking): `nomad job history bifrost` lists versions 22 to 27, which shows Nomad keeps six. After five more updates, version 26 is gone. Say what to do then: re-register the pre-cutover jobspec, for example a targeted apply of `nomad_job.bifrost` from the parent commit with `bifrost_db_secret` pointing at KV.
- f3 (docs, non-blocking): the dedicated-roles table in workload-identity-chain.md is now incomplete. Add the `postgres-<job>` row (read `postgres/creds/<job>`, `bifrost` today) and soften "nothing checks".
- f4 (nit): rewrap the two long prose lines.

## Notes

- One thing the live checks could not show yet: whether renewal extends VALID UNTIL. The live user's rolvaliduntil is 2026-12-12 20:45:53Z, one hour after its mint. Vault's postgres plugin has a default renew statement (`ALTER ROLE ... VALID UNTIL '{{expiration}}'`) and consul-template renews at about two thirds of the TTL. Neither spike observed that renewal, though. If the extension did not happen, Bifrost's pool could not open new connections after the first hour. Worth one `rolvaliduntil` check after about 20:30Z before calling r8 fully settled.
- `postgres/rotate-root/postgres` is not in the developer grants. Only an admin-policy token can run the rotation the comments prescribe. That is acceptable, but a reader may not expect it.
- The new bifrost.hcl comment joins two clauses with a semicolon. It is too minor to raise as a finding.
