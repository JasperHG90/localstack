---
type: component
title: Dex, OpenObserve's sign-in through Vault
description: "Dex v2.44.0 on ubuntu turns a Vault sign-in into the JWTs OpenObserve needs. It keeps its keys in Postgres, reads every secret from its environment, is reached through the edge at dex.lab.orangecluster.nl, and has one client, OpenObserve. Covers where it runs, why there, the secrets, the checks run on 2026-12-11 and the traps."
tags: [dex, oidc, openobserve, vault, ubuntu, component]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-12-11
stale_after: 2027-03-11
sources:
  - id: dex-jobspec
    resource: deployments/applications/services/dex.hcl
  - id: dex-config
    resource: deployments/applications/services/dex/config.yaml
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: app-database
    resource: deployments/applications/database.tf
  - id: infra-oidc
    resource: deployments/infrastructure/oidc.tf
  - id: haproxy-jobspec
    resource: deployments/infrastructure/services/haproxy.hcl
  - id: dex-test
    resource: cli/tests/test_dex.py
---

# Dex, OpenObserve's sign-in through Vault

Dex exists for one reason. OpenObserve's only single sign-on is `O2_DEX_*`,
and it reads the access token as a JWT. Vault's access token is opaque, so
OpenObserve cannot use Vault directly (spike:openobserve-enterprise/3 and 4).
Dex is a client of Vault's `lab` provider, and OpenObserve is a client of Dex
([ADR 0057](/decisions/0057-openobserve-signs-people-in-through-dex-in-front-of-vault.md)).
How OpenObserve maps groups to roles is in
[OpenObserve](/components/openobserve.md).

## The flow

1. OpenObserve's "Login with SSO" sends the browser to
   `https://dex.lab.orangecluster.nl/dex/auth` with client `openobserve`.
2. Dex sends it on to Vault's authorize page through its `vault` connector,
   with scopes `openid email groups`.
3. Vault returns to `https://dex.lab.orangecluster.nl/dex/callback`. Dex
   reads the email and the `groups` claim, then returns to
   `https://openobserve.lab.orangecluster.nl/config/redirect`.
4. OpenObserve trades the code at Dex's token endpoint and checks the token
   against Dex's keys. Both calls go through the edge, because one URL,
   `O2_DEX_BASE_URL`, serves the browser and OpenObserve alike
   (spike:openobserve-enterprise/11).

## What runs where

| Piece | Root | Where |
|---|---|---|
| `nomad_job.dex`, 100 MHz and 64 MB | applications | ubuntu, `network_mode = "host"`, web on 5556, telemetry on `127.0.0.1:5558` |
| Postgres database and role `dex`, KV `default/dex/postgres` | applications | firebat, Vault |
| KV `default/dex/openobserve-client` and `default/openobserve/dex`, one random secret | applications | Vault |
| `vault_identity_oidc_client.dex`, confidential, `operators` assignment, KV `default/dex/vault-client` | infrastructure | Vault |
| HAProxy `dex.lab.orangecluster.nl` to `192.168.2.47:5556` | infrastructure | firebat |
| ufw rule admitting `192.168.2.30` alone to 5556 | applications | ubuntu |

It runs on ubuntu because orangepi4a, beside OpenObserve, had about 8 MB of
Nomad memory left on 2026-12-11, while `oauth2-proxy-openobserve` still held
128 MB there (it was removed on 2026-12-12). Dex keeps no local state, so it can run anywhere the edge
reaches. Nomad measured 8.9 MiB resident at idle after the first deploy.
Spike 11 saw 25 to 35 MB through sign-ins.

## Config and secrets

The config is `deployments/applications/services/dex/config.yaml`, loaded
with `yamlencode(yamldecode(templatefile(...)))` (ADR 0056). It holds no
secret. Dex expands `$DEX_*` in its storage and connector config, and the
static client reads its secret from `secretEnv`. A template in `dex.hcl`
fills those variables from the three Vault paths under `default/dex/`, the
only prefix the job's bare `vault {}` may read. The issuer and OpenObserve's
redirect are `local.dex_issuer` and `local.openobserve_dex_redirect_url` in
the applications `services.tf`, shared by Dex's config and OpenObserve's
jobspec. The infrastructure root's `local.dex_redirect_url` must equal the
issuer plus `/callback`: nothing links the two roots but that string.

`insecureSkipEmailVerified` is set because Vault's email claim carries no
`email_verified`. `insecureEnableGroups` passes Vault's `groups` claim on.

## Checks run on 2026-12-11

After both applies, by curl:

- The discovery document names issuer `https://dex.lab.orangecluster.nl/dex`.
- `/dex/auth` for client `openobserve` answers 302 to `/dex/auth/vault`,
  which answers 302 to Vault's authorize page with Dex's client id.
- OpenObserve's `/config/dex_login` points at Dex.
- Root lists custom role `fulladmin`, with AllowAll on streams.
- Logs, traces and metrics kept arriving: rows from the last three minutes
  in `nomad`, `journal`, `default` traces and host metrics.
- `openobserve.lab` still answers with the proxy's sign-in page.

The `keys` table in the `dex` database holds Dex's signing key. A Dex restart was
not tried live: the deploy token got 403 on `nomad alloc restart`. Spike 11
showed the key and its id survive a restart on Postgres.

The operator signed in through Dex in a browser on 2026-12-12 and landed
with admin rights, which let `openobserve-proxy-removal` take the proxy away.

## Traps

- **Losing the `dex` database breaks SSO until OpenObserve restarts.** Dex
  makes a new key, and OpenObserve never refetches its cached keys on an
  unknown key id (spike:openobserve-enterprise/11).
- **A sign-in just after a key rotation can fail once.** Dex rotates every
  six hours. If OpenObserve fetched the keys in the two minutes before, its
  copy outlives the rotation by up to two minutes.
- **Dex exits at start when Vault's discovery does not answer.** The
  connector fetches it at start. Nomad restarts the task, so it comes back
  once Vault does.
- **Sign-in depends on the edge.** OpenObserve reaches Dex only through
  HAProxy, so an edge outage stops SSO, while root and ingest, which call
  5080 directly, keep working.
