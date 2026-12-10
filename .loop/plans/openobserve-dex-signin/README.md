---
type: plan
title: 'Plan: openobserve-dex-signin'
description: Sign in to OpenObserve once through Vault and Dex as a full admin, and remove oauth2-proxy-openobserve.
slug: openobserve-dex-signin
depends_on: [openobserve-enterprise]
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T09:03:04+00:00'
---

# openobserve-dex-signin

Relayed from: openobserve-enterprise, split by plan.split on 2026-12-09

## Intent

After `openobserve-enterprise`, OpenObserve runs the Enterprise build with
OpenFGA roles, but a browser still passes two logins: Vault through
`oauth2-proxy-openobserve`, then OpenObserve's root user. The outcome that
shows it worked: the operator opens `https://openobserve.lab.orangecluster.nl`,
signs in once through Vault and lands with custom role `fulladmin` (200 on
POST users and POST roles), and the `oauth2-proxy-openobserve` job is gone.

1. **Sign-in goes through Dex.** OpenObserve's only SSO settings are
   `O2_DEX_*`. Pointed straight at Vault it fails, because it decodes the
   access token as a JWT and Vault's is an opaque `hvb.` token
   (spike:openobserve-enterprise/3, spike:openobserve-enterprise/4). Dex
   v2.44.0 in between, with an `oidc` connector to Vault's `lab` provider,
   works end to end (spike:openobserve-enterprise/5; the working Dex config
   and OpenObserve env are in that spike's `stdout.txt`). Dex runs as a new
   Nomad job in the applications root on orangepi4a, port 5556, at the public
   host `dex.lab.orangecluster.nl`. `O2_DEX_BASE_URL` serves both the browser
   redirect and OpenObserve's own token and JWKS calls, so the issuer is the
   public `https://dex.lab.orangecluster.nl/dex` and those calls loop through
   the edge. The edge certificate comes from Let's Encrypt, so OpenObserve's
   own CA bundle trusts it (spike 11 mounted a bundle only for its test CA).
2. **Dex stores its state in Postgres** (database and role `dex`). Memory
   storage loses Dex's signing key on restart, and OpenObserve caches the
   JWKS for up to six hours. On Postgres Dex keeps its key across a restart.
   OpenObserve does not refetch on an unknown key, so if the `dex` database
   is lost or recreated, sign-in fails until OpenObserve restarts
   (spike:openobserve-enterprise/11). `.okf/components/openobserve.md`
   records that step.
3. **Vault side.** The infrastructure root adds a confidential
   `vault_identity_oidc_client "dex"` in `deployments/infrastructure/oidc.tf`
   with redirect URI `https://dex.lab.orangecluster.nl/dex/callback`, the
   `operators` assignment and scopes `openid email groups`, and writes it to
   KV `default/dex/vault-client` in `deployments/infrastructure/secrets.tf`.
   The applications root mints Dex's static client secret for OpenObserve and
   writes it under both `default/dex/` and `default/openobserve/`.
4. **Groups to roles.** `O2_MAP_GROUP_TO_ROLE=true` binds only custom roles:
   Vault group `admin` does not reach the built-in admin role, a custom role
   cannot be named `admin`, and root cannot promote an SSO user
   (spike:openobserve-enterprise/10). So the applications root creates custom
   role `fulladmin` with AllowAll on every resource type the API lists, as
   root over Basic auth on `127.0.0.1:5080`, beside
   `terraform_data.openobserve_alloy_token` in
   `deployments/applications/services.tf`. The infrastructure root adds
   `vault_identity_group "fulladmin"` with the operator's entity in
   `deployments/infrastructure/identity.tf`. Everyone else signs in with
   `O2_DEX_DEFAULT_ROLE=viewer`, including a user whose groups match no role.
5. **The edge.** `openobserve.lab` goes straight to OpenObserve on
   `192.168.2.29:5080`. The `oauth2-proxy-openobserve` job, its redirect URI,
   its two KV paths, its firewall entry and its line in
   `scripts/check_oauth2_proxy_guard.py` go. Dex gets a backend at
   `192.168.2.29:5556` and a firewall rule admitting `192.168.2.30` alone.
   The build deletes the 4183 ufw rule on orangepi4a by hand and runs
   `vault kv metadata delete` on the two `default/oauth2-proxy-openobserve/`
   paths, as ADR 0043 did for MLflow.
6. **Apply order.** Infrastructure first (Dex client, group, edge routes,
   proxy removal), then applications (database, Dex, OpenObserve's Dex env,
   the `fulladmin` role).

## Problems

- P1: Reaching OpenObserve takes two logins, Vault through `oauth2-proxy-openobserve` and then OpenObserve's root user

## Goals

- G1: One Vault sign-in reaches OpenObserve, with the operator a full admin there

## Outcomes

### O1: The operator signs in to OpenObserve once through Vault and Dex with role fulladmin, and oauth2-proxy-openobserve is gone
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/services/dex.hcl`, `deployments/applications/database.tf`, `deployments/applications/secrets.tf`, `deployments/applications/services.tf`, `deployments/applications/services/openobserve.hcl`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/identity.tf`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/services/haproxy.hcl`, `deployments/infrastructure/services/oauth2-proxy-openobserve.hcl`, `scripts/check_oauth2_proxy_guard.py`, `cli/tests/api/test_haproxy.py`, `new:cli/tests/test_dex.py`
- checked by: tests that the edge sends `openobserve.lab` to 5080 and `dex.lab` to 5556, that Dex uses postgres storage and the public issuer, that Vault group `fulladmin` holds the operator, and that no oauth2-proxy-openobserve job, KV path or redirect URI remains; live, a browser sign-in goes through Dex and Vault once and lands with role `fulladmin`, and still works after a Dex restart
- seen by: operator

### O2: The knowledge bundle, the edge diagram and the user docs describe sign-in through Dex
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/openobserve.md`, `.okf/components/edge-proxy.md`, `.okf/architecture/cluster-c4/edge.drawio`, `docs/reference/edge-routes.md`, `docs/reference/vault-human-auth.md`
- checked by: `kmctl check` passing, and no page still describing oauth2-proxy-openobserve as current
- seen by: operator

## Could invalidate this plan

- Group to admin: settled by spike:openobserve-enterprise/10. The custom
  role and Vault group in point 4 give full admin rights.
- Dex on Postgres behind the edge: settled by
  spike:openobserve-enterprise/11, with the key-loss catch in point 2.
