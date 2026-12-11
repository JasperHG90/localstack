---
type: plan
title: 'Plan: openobserve-dex-signin'
description: Sign in to OpenObserve through Vault and Dex as a full admin, while oauth2-proxy-openobserve still guards the route; a follow-up ticket removes the proxy once the operator has signed in.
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

OpenObserve runs the Enterprise build with OpenFGA roles, but a browser still
passes two logins: Vault through `oauth2-proxy-openobserve`, then
OpenObserve's root user. The operator asked on 2026-12-11 why the proxy is
still there. This ticket adds sign-in through Vault and Dex. The ticket
`openobserve-proxy-removal` removes the proxy afterwards.

The order is a safety rule: OpenObserve never goes without a working sign-in
gate. This ticket adds Dex while the proxy still guards
`openobserve.lab.orangecluster.nl`. The operator then signs in once in a
browser through Dex and lands as `fulladmin`. Only after they confirm that in
chat does `openobserve-proxy-removal` take the proxy away. The root user and
every ingest token (Alloy, Prometheus, the host and Postgres collectors) keep
working throughout, because they call `192.168.2.29:5080` with Basic auth and
never pass the edge.

The outcome that shows it worked: Dex's discovery document answers at
`https://dex.lab.orangecluster.nl/dex/.well-known/openid-configuration` with
that issuer; `/dex/auth` for client `openobserve` redirects to Vault's
authorize page; OpenObserve's `/config/dex_login` points at Dex; custom role
`fulladmin` exists in OpenObserve; ingest still lands. Then the operator signs
in through Dex in a browser and gets 200 on creating a user.

1. **Sign-in goes through Dex.** OpenObserve's only SSO settings are
   `O2_DEX_*`. Pointed straight at Vault it fails, because it decodes the
   access token as a JWT and Vault's is an opaque `hvb.` token
   (spike:openobserve-enterprise/3, spike:openobserve-enterprise/4). Dex
   v2.44.0 in between, with an `oidc` connector to Vault's `lab` provider,
   works end to end (spike:openobserve-enterprise/5). `O2_DEX_BASE_URL` serves
   both the browser redirect and OpenObserve's own token and JWKS calls, so
   the issuer is the public `https://dex.lab.orangecluster.nl/dex` and those
   calls loop through the edge (spike:openobserve-enterprise/11). The edge
   certificate is the Let's Encrypt wildcard, which OpenObserve's own CA
   bundle trusts, and `*.lab.orangecluster.nl` already resolves to the edge.
   `O2_DEX_NATIVE_LOGIN_ENABLED=true` keeps the root user's password login.
2. **Dex runs on ubuntu, not orangepi4a.** Measured read-only on 2026-12-11:
   orangepi4a has 3848 MB, Nomad reserves 512 MB, and its running
   allocations hold 3328 MB without OpenFGA's prestart task. That leaves
   about 8 MB, and the proxy keeps its 128 MB until the follow-up ticket.
   ubuntu (`192.168.2.47`) has 3784 MB with 2240 MB allocated. Dex holds no
   local state, so it can run anywhere: a Nomad job in the applications root
   pinned to ubuntu, port 5556, host networking, 100 MHz and 64 MB (spike 11
   measured 25 to 35 MB resident). Its health endpoint is on the telemetry
   listener at `127.0.0.1:5558`, so the Consul check stays on loopback.
3. **Dex stores its state in Postgres** (database and role `dex`). Memory
   storage loses Dex's signing key on restart, and OpenObserve caches the
   JWKS for up to six hours. On Postgres Dex keeps its key across a restart.
   OpenObserve does not refetch on an unknown key, so if the `dex` database
   is lost or recreated, sign-in fails until OpenObserve restarts
   (spike:openobserve-enterprise/11). `.okf/components/openobserve.md`
   records that step.
4. **Dex's config is a native YAML file** (ADR 0056):
   `deployments/applications/services/dex/config.yaml`, loaded with
   `yamlencode(yamldecode(templatefile(...)))`. It holds no secret and no
   consul-template action: Dex expands `$VAR` in its storage and connector
   config, and a static client reads its secret from `secretEnv`. A template
   in `dex.hcl` puts the Postgres login, the Vault client and OpenObserve's
   client secret into the task's environment from Vault. Checked locally
   against the pinned image on 2026-12-11: the file loads, Dex starts on
   Postgres, the connector reads Vault's discovery, and the token endpoint
   accepts the `secretEnv` secret and refuses a wrong one.
5. **Vault side.** The infrastructure root adds a confidential
   `vault_identity_oidc_client "dex"` in `deployments/infrastructure/oidc.tf`
   with redirect URI `https://dex.lab.orangecluster.nl/dex/callback`, the
   `operators` assignment, its key registration and its line in
   `local.oidc_provider_client_ids`. It writes the client to KV
   `default/dex/vault-client` in `deployments/infrastructure/secrets.tf`. The
   applications root mints OpenObserve's Dex client secret and writes it to
   `default/dex/openobserve-client` and `default/openobserve/dex`, one copy
   under each job's own prefix, and the Dex Postgres login to
   `default/dex/postgres`.
6. **Groups to roles.** `O2_MAP_GROUP_TO_ROLE=true` binds only custom roles:
   Vault group `admin` does not reach the built-in admin role, a custom role
   cannot be named `admin`, and root cannot promote an SSO user
   (spike:openobserve-enterprise/10). So the applications root runs
   `scripts/openobserve_push_admin_role.sh` on every apply, beside the other
   OpenObserve pushes in `deployments/applications/services.tf`. As root over
   Basic auth through the SSH tunnel the other pushes use, it creates custom
   role `fulladmin` when it is missing and grants AllowAll on every resource
   type `GET /api/default/resources` lists. The infrastructure root adds
   `vault_identity_group "fulladmin"` with the operator's entity, and no
   policy, in `deployments/infrastructure/identity.tf`. Everyone else signs
   in with `O2_DEX_DEFAULT_ROLE=viewer`, including a user whose groups match
   no role.
7. **The edge.** HAProxy gets `dex.lab.orangecluster.nl` with a backend at
   `192.168.2.47:5556`. The applications root's firewall entry admits
   `192.168.2.30` alone to 5556 on ubuntu. `openobserve.lab` stays on the
   proxy at `192.168.2.29:4183` in this ticket.
8. **Apply order and scope.** Infrastructure first (Dex client, group, KV
   path, edge route), then applications (database, role, secrets, firewall,
   Dex, OpenObserve's Dex env, the `fulladmin` push). Each apply is a saved
   plan with `-target` limited to this ticket's resources, and every resource
   the plan lists is accounted for before it is applied. The OpenObserve job
   update restarts OpenObserve once; ingest callers retry.
9. **Live checks after apply**, all by curl: the discovery document and its
   issuer; `/dex/auth?client_id=openobserve&...` answering 302 to
   `/dex/auth/vault` and on to Vault's authorize page; OpenObserve's
   `/config/dex_login` on loopback naming Dex; `fulladmin` listed by
   `GET /api/default/roles` as root; an ingest stream still growing; a Dex
   restart keeping the same `kid`. The browser sign-in is the operator's.

## Problems

- P1: Reaching OpenObserve takes two logins, Vault through `oauth2-proxy-openobserve` and then OpenObserve's root user

## Goals

- G1: One Vault sign-in reaches OpenObserve, with the operator a full admin there

## Outcomes

### O1: OpenObserve offers sign-in through Dex and Vault, and the operator's Vault group maps to custom role fulladmin, while oauth2-proxy-openobserve still guards the route
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/services/dex.hcl`, `new:deployments/applications/services/dex/config.yaml`, `new:scripts/openobserve_push_admin_role.sh`, `deployments/applications/database.tf`, `deployments/applications/secrets.tf`, `deployments/applications/services.tf`, `deployments/applications/services/openobserve.hcl`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/identity.tf`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/services/haproxy.hcl`, `cli/tests/api/test_haproxy.py`, `new:cli/tests/test_dex.py`, `new:cli/tests/test_openobserve_admin_role.py`
- checked by: tests that the edge sends `dex.lab` to `192.168.2.47:5556` and still sends `openobserve.lab` to the proxy, that Dex runs on ubuntu on Postgres with the public issuer and no secret in its config file, that OpenObserve's Dex env points at that issuer and keeps native login, that Vault group `fulladmin` holds the operator, and that the push script creates `fulladmin` with AllowAll on every listed resource without a secret on a command line; live, curl sees the discovery document, the authorize redirect to Vault and OpenObserve's redirect to Dex, `fulladmin` exists, and ingest still lands
- seen by: operator

### O2: The knowledge bundle, the edge diagram and the user docs describe sign-in through Dex
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:.okf/components/dex.md`, `.okf/components/openobserve.md`, `.okf/components/edge-proxy.md`, `.okf/nodes/ubuntu.md`, `.okf/architecture/cluster-c4/edge.drawio`, `docs/reference/edge-routes.md`, `docs/reference/vault-human-auth.md`
- checked by: `kmctl check` passing, and the pages naming Dex, `fulladmin` and the browser check the operator still owes
- seen by: operator

### O3: oauth2-proxy-openobserve is removed by its own ticket, after the operator confirms a browser sign-in through Dex
- kind: follow-up
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/infrastructure/services/oauth2-proxy-openobserve.hcl`
- checked by: an `openobserve-proxy-removal` ticket registered as a stub that depends on this one and says it waits for the operator's confirmation in chat
- seen by: operator

## Could invalidate this plan

- Group to admin: spike:openobserve-enterprise/10 showed Vault group `admin`
  does not reach the built-in admin role. Settled for this plan by
  spike:openobserve-dex-signin/1: the custom role and Vault group in point 6
  give 200 on POST users and POST roles, and granting the role twice
  succeeds, so the push can run on every apply.
- Dex on Postgres behind the edge: settled by
  spike:openobserve-enterprise/11, with the key-loss catch in point 3.
