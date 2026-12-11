---
type: verdict
title: 'Verdict: openobserve-dex-signin plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-dex-signin: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T12:47:10+00:00'
slug: openobserve-dex-signin
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. The two risks it lists are settled by spikes whose evidence answers them. The repository claims the plan rests on hold: workload secret prefixes, the groups claim, Postgres reach from ubuntu, the edge and firewall shape, and the push-script pattern. The safety order the operator asked for is kept, because `openobserve.lab` stays on the proxy and removal is the separate stub ticket `openobserve-proxy-removal`, which depends on this one. The 2.0 facts match the prose.

## Checked

- Spikes: openobserve-enterprise/3 and 4 show direct Vault sign-in fails on the opaque `hvb.` access token. Spike 5 shows Dex v2.44.0 in between works. Spike 10 shows group `admin` cannot reach the built-in admin role. Spike 11 shows Dex on Postgres behind TLS keeps its kid across a restart, and that OpenObserve makes its token and JWKS calls through the public issuer. It also records the rotation catch the plan writes into point 3. openobserve-dex-signin/1 shows custom role `fulladmin` plus Vault group `fulladmin` gives 200 on POST users and POST roles, and that granting twice is idempotent. All ran on the pinned v1.2.0 image.
- SSRF guard: spike 11 reached Dex on a private docker address with no SSRF setting, so the private-IP guard that forced the bifrost-forwarder does not cover the Dex calls to `192.168.2.30`.
- Vault: `oidc/groups.json` emits `identity.entity.groups.names`, so a policy-less group `fulladmin` shows up in the claim. The `operators` assignment and `local.oidc_provider_client_ids` exist as the plan describes (`deployments/infrastructure/oidc.tf`). The `nomad-workloads` policy grants `secret/data/<namespace>/<job>/*` (`bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2`), which is why each job gets its own KV copy (`default/dex/*`, `default/openobserve/dex`).
- Network: the Postgres firewall on firebat admits 192.168.0.0/16 on 5432, so Dex on ubuntu can reach it. The applications `firewall_rules` already carries single-caller `.30` entries for ubuntu (registry). The HAProxy acl/backend shape in `deployments/infrastructure/services/haproxy.hcl` takes a new host. OpenObserve already resolves `*.lab` through the edge (`AWS_ENDPOINT_URL_STS`).
- Proxy path: `oauth2-proxy-openobserve.hcl` passes neither a basic nor a bearer Authorization header, so OpenObserve's `/config/redirect` and its `auth_tokens` cookie work behind it.
- Pushes: `terraform_data.openobserve_*` provisioners in `deployments/applications/services.tf` call `scripts/openobserve_push_*.sh` over SSH as root, the pattern point 6 copies.
- Facts: O1 (behaviour, no needs) lists every changed file the prose names. O2 is support and needs O1. O3 is the follow-up with a registered stub that depends on this ticket. P1 is one cause.

## Findings

None.

## Notes

Not findings, because building answers them faster:
- The applications apply changes the Dex job and OpenObserve's env together. Make the OpenObserve job depend on the Dex job (and the edge route already applied) so OpenObserve never restarts against a Dex that is not up yet. Whether v1.2.0 fetches Dex discovery at startup was not measured.
- Vault's provider issues no refresh token. With `offline_access`, Dex's oidc connector may fail a refresh, so an OpenObserve session can end at the id-token TTL and ask for a new sign-in. That costs the operator a sign-in, and no gate is lost.
- The eval has no rows yet. Fill it from O1's checked-by before signing.
