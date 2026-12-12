---
type: plan
title: 'Plan: openobserve-proxy-removal'
description: Remove oauth2-proxy-openobserve and send openobserve.lab straight to OpenObserve, once the operator has confirmed a browser sign-in through Dex as fulladmin.
slug: openobserve-proxy-removal
status: draft
depends_on: [openobserve-dex-signin]
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T12:44:44+00:00'
---

# openobserve-proxy-removal

Relayed from: openobserve-dex-signin, 2026-12-11

## Intent

`openobserve-dex-signin` added sign-in through Vault and Dex while
`oauth2-proxy-openobserve` still guarded `openobserve.lab.orangecluster.nl`.
The gate for this ticket was the operator's browser sign-in through Dex. On
2026-12-12 the operator confirmed in chat that it worked: "Login with SSO"
went through Dex and Vault and landed as an admin. This ticket removes the
proxy, so a browser passes Vault once.

1. **The edge.** HAProxy's `openobserve` backend in
   `deployments/infrastructure/services/haproxy.hcl` moves from
   `192.168.2.29:4183` to OpenObserve's `192.168.2.29:5080`. The
   applications root's `openobserve` firewall entry already admits
   `192.168.2.30` to 5080, so no rule changes there.
2. **The proxy goes, in the infrastructure root.** `nomad_job.oauth2_proxy_openobserve`
   and its jobspec `deployments/infrastructure/services/oauth2-proxy-openobserve.hcl`;
   the `oauth2_proxy_openobserve` firewall entry (4183 on orangepi4a) in
   `services.tf`; `local.openobserve_redirect_url` and its line in
   `vault_identity_oidc_client.oauth2_proxy`'s `redirect_uris` in `oidc.tf`
   (an in-place update: the dash and registry-ui URIs stay); the two KV
   writes `default/oauth2-proxy-openobserve/oidc` and `/cookie` in
   `secrets.tf`. The shared `random_password.oauth2_proxy_cookie_secret` and
   the `oauth2_proxy` client stay, because the other two proxies use them.
3. **What Terraform's destroy leaves behind**, removed by hand after the
   apply: the ufw rule `allow from 192.168.2.30 to any port 4183 proto tcp`
   on orangepi4a (`null_resource.firewall` only ever adds rules, see
   `.okf/practices/ufw-rules-outside-user-rules.md`), and the KV metadata of
   the two paths (`delete_all_versions = false` keeps their versions),
   removed with `vault kv metadata delete` as ADR 0043 did for MLflow.
4. **Dash.** The `openobserve` tile in
   `deployments/applications/services/dash/tiles.json` drops the
   `oauth2-proxy-openobserve` job, and its `auth` line says the UI signs in
   through "Login with SSO" (Vault through Dex), with the root user kept for
   break-glass. `applications/dash/backend/tests/test_tiles.py` follows.
5. **Tests and checks.** `cli/tests/api/test_haproxy.py` asserts the edge
   sends `openobserve.lab` to `192.168.2.29:5080` and no jobspec or Terraform
   names the proxy; the two proxy-pinning tests go. `cli/tests/test_dex.py`'s
   docstring drops "still guards". `scripts/check_oauth2_proxy_guard.py`
   drops the jobspec from its list, and its docstring drops OpenObserve and
   the pre-commit hook that commit `be848293` deleted.
6. **The comment in OpenObserve's jobspec.** The header of
   `deployments/applications/services/openobserve.hcl` says browsers reach it
   only through the proxy. That becomes false, and a reader would believe a
   gate exists that does not, so it is fixed. The jobspec text is part of
   `nomad_job.openobserve`, so the applications apply re-registers
   OpenObserve once. Ingest callers retry, as in every earlier OpenObserve
   update.
7. **Native root login stays on.** ADR 0057 makes
   `O2_DEX_NATIVE_LOGIN_ENABLED` a **MUST**, and the reasons hold once the
   edge points at 5080: the root user is the way in when Vault is sealed or
   Dex or its database is down, and the scripts that push alerts,
   dashboards, roles and tokens use root over Basic auth. Turning the form
   off would not hide the password from the edge either: every `/api/` path
   on 5080 accepts root's Basic auth, and the edge now forwards all of them.
   The password is a 32-character `random_password` in Vault
   (`default/openobserve/root`). So this ticket changes no OpenObserve
   setting, and the knowledge pages say that root's login is now reachable
   through the edge without a Vault sign-in in front.
8. **Docs and knowledge.** `docs/reference/edge-routes.md`,
   `docs/how-to/send-traces-to-openobserve.md`,
   `docs/explanation/vault-login-mfa.md`, `docs/reference/vault-login-mfa.md`,
   `docs/reference/monitoring.md`, `docs/reference/vault-human-auth.md` (the
   openobserve copy of the client secret goes),
   `.okf/components/terraform-roots.md` (two oauth2-proxy instances, not
   three, and a new cross-root coupling: HAProxy's literal
   `192.168.2.29:5080` must match OpenObserve's port and node in the
   applications root), `.okf/components/openobserve.md`,
   `.okf/components/dex.md`, `.okf/components/edge-proxy.md`,
   `.okf/components/observability-pipeline.md`, `.okf/nodes/orangepi4a.md`,
   `.okf/nodes/firebat.md`, `.okf/nodes/placement.md`,
   `.okf/architecture/cluster-c4.md` and its `edge.drawio` (the proxy box and
   its two edges go, HAProxy routes straight to OpenObserve). No new decision
   record: ADR 0057 already decided both the removal and native login.
9. **Apply.** From main after landing, each root with a full saved plan,
   every listed resource accounted for. The firewall `null_resource`s and
   the `terraform_data` pushes replace on every apply. Infrastructure first
   (edge to 5080, then the proxy and its paths go), then applications (dash
   tiles, OpenObserve's jobspec comment).
10. **Live checks**, by curl: `https://openobserve.lab.orangecluster.nl`
    serves OpenObserve's login page, not the proxy's; `/config/dex_login`
    through the edge redirects to Dex, and Dex on to Vault; rows from the
    last few minutes land in the `nomad` stream; Nomad lists no
    `oauth2-proxy-openobserve` job; ufw on orangepi4a has no 4183 rule; the
    two KV paths are gone. The operator then signs in once more in a
    browser.

## Problems

- P1: OpenObserve still sits behind oauth2-proxy-openobserve, so a browser passes Vault twice

## Goals

- G1: One Vault sign-in reaches OpenObserve

## Outcomes

### O1: The edge sends openobserve.lab straight to OpenObserve and oauth2-proxy-openobserve is gone
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services.tf`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/services/haproxy.hcl`, `deployments/infrastructure/services/oauth2-proxy-openobserve.hcl`, `deployments/applications/services/openobserve.hcl`, `deployments/applications/services/dash/tiles.json`, `scripts/check_oauth2_proxy_guard.py`, `cli/tests/api/test_haproxy.py`, `cli/tests/test_dex.py`, `applications/dash/backend/tests/test_tiles.py`
- checked by: tests that the edge sends `openobserve.lab` to `192.168.2.29:5080`, that no jobspec, KV write, firewall entry or redirect URI names the proxy, and that the dash tile lists only `openobserve`; live, curl sees OpenObserve's login page and the redirect to Dex and Vault through the edge, fresh rows in `nomad`, no proxy job, no 4183 ufw rule and no proxy KV path
- seen by: operator

### O2: The docs, the knowledge bundle and the edge diagram describe OpenObserve without the proxy
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `docs/reference/edge-routes.md`, `docs/reference/vault-human-auth.md`, `.okf/components/terraform-roots.md`, `docs/how-to/send-traces-to-openobserve.md`, `docs/explanation/vault-login-mfa.md`, `docs/reference/vault-login-mfa.md`, `docs/reference/monitoring.md`, `.okf/components/openobserve.md`, `.okf/components/dex.md`, `.okf/components/edge-proxy.md`, `.okf/components/observability-pipeline.md`, `.okf/nodes/orangepi4a.md`, `.okf/nodes/firebat.md`, `.okf/nodes/placement.md`, `.okf/architecture/cluster-c4.md`, `.okf/architecture/cluster-c4/edge.drawio`
- checked by: `kmctl check`, `just pre_commit` and the CLI suite passing; no page under `docs/` or `.okf/components`, `.okf/nodes` or `.okf/architecture` naming port 4183, "three oauth2-proxy" or an openobserve copy of the oauth2-proxy client; no `oauth2_proxy_openobserve` cell in `edge.drawio`; and every page that names `oauth2-proxy-openobserve` saying it was removed
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve on 5080 may not serve the edge's request the way the proxy
  did: the login page at `/`, and `/config/dex_login` pointing at Dex with
  the `openobserve.lab` redirect. A request from firebat to
  `192.168.2.29:5080` with the edge's `Host` header is the same hop HAProxy
  will make. Settled by spike:openobserve-proxy-removal/1: `/` answers a
  relative 308 to `/web/`, which serves OpenObserve's page, and
  `/config/dex_login` leads through Dex to Vault's authorize page.
