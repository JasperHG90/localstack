---
type: eval
title: 'Eval: openobserve-dex-signin'
description: 'Definition of done for openobserve-dex-signin: 9 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T12:48:18+00:00'
slug: openobserve-dex-signin
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus-dex-signin
  hash: d8cb3e76927ec6c0a5cb08fe1b9840e4262a1afba618879155143580c5cb635a
  at: '2026-12-11T12:48:18+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Dex's config is the native file deployments/applications/services/dex/config.yaml, round-tripped by Terraform, with issuer https://dex.lab.orangecluster.nl/dex, postgres storage on database dex, one static client openobserve redirecting to https://openobserve.lab.orangecluster.nl/config/redirect, one oidc connector to Vault's lab provider with callback https://dex.lab.orangecluster.nl/dex/callback and scopes openid email groups, web on 0.0.0.0:5556 and telemetry on 127.0.0.1, and no secret in the file
  Fails when: the file is missing or not loaded through yamlencode(yamldecode(templatefile(...))), the issuer is anything but the public URL, storage is not postgres database dex, the client or connector differ from the above, a password or client secret appears in the file instead of $DEX_* or secretEnv, or the web or telemetry listener differs
- r2: the dex job runs on ubuntu with host networking on static port 5556, uses ghcr.io/dexidp/dex pinned by digest alone, renders its Postgres login, its Vault client and OpenObserve's client secret into env from Vault paths under default/dex/, and checks /healthz/ready on loopback
  Fails when: the job is not constrained to ubuntu, is not host networked, port 5556 is not static, the image is not pinned by digest alone, any DEX_* secret is a literal or comes from a path outside default/dex/, or the health check is not /healthz/ready at 127.0.0.1
- r3: OpenObserve's jobspec enables Dex sign-in at the public issuer (from one local shared with Dex's config) with client openobserve and redirect /config/redirect, maps groups to custom roles with viewer as the default role in org default, keeps native root login on, and reads its client secret from default/openobserve/dex
  Fails when: O2_DEX_ENABLED is not true, O2_DEX_BASE_URL is not the shared issuer local, the client id or redirect differ, O2_MAP_GROUP_TO_ROLE is not true, the default role is not viewer, O2_DEX_NATIVE_LOGIN_ENABLED is not true, or the client secret is a literal or comes from another path
- r4: the infrastructure root has a confidential Vault OIDC client dex with redirect URI https://dex.lab.orangecluster.nl/dex/callback, the operators assignment, its key registration and its entry in local.oidc_provider_client_ids, writes it to KV default/dex/vault-client, and has Vault group fulladmin holding the operator entity with no policy
  Fails when: the client is missing, not confidential, lacks the callback or the operators assignment, is not allowed on the key or the provider, the KV write is missing or at another path, or group fulladmin is missing, has a policy, or lacks the operator
- r5: the applications root creates Postgres role and database dex, writes the Dex login to default/dex/postgres, and writes one random OpenObserve client secret to both default/dex/openobserve-client and default/openobserve/dex
  Fails when: the dex role or database is missing, the login KV path differs, or the two client secret copies come from different sources or sit at other paths
- r6: the edge sends dex.lab.orangecluster.nl to 192.168.2.47:5556 and still sends openobserve.lab.orangecluster.nl to oauth2-proxy-openobserve on 4183, and ubuntu's firewall admits only 192.168.2.30 to 5556
  Fails when: the dex route is missing or points elsewhere, openobserve.lab points anywhere but the proxy's port, or the dex firewall entry admits any other source or host
- r7: a push run on every apply after the OpenObserve job creates custom role fulladmin when missing and grants AllowAll on every resource type OpenObserve lists, idempotently, failing on a refused write or an empty resource list, with the root password never on a command line or in output
  Fails when: terraform_data.openobserve_admin_role does not run on every apply after nomad_job.openobserve, does not pass role fulladmin, the script posts a role that exists, misses a listed resource type, exits 0 on a refused write or an empty list, or leaks the root password
- r8: a draft decision record and the knowledge bundle, edge diagram and docs describe sign-in through Dex while the proxy stays until openobserve-proxy-removal; repo hooks, the CLI suite and kmctl check pass
  Fails when: no record under .okf/decisions/ names Dex, .okf/components/dex.md is missing, kmctl check fails, just pre_commit fails, or the CLI suite fails
- r9 (judgment): after both applies: Dex's discovery document at https://dex.lab.orangecluster.nl/dex/.well-known/openid-configuration names that issuer; /dex/auth for client openobserve answers 302 through /dex/auth/vault to Vault's authorize page; OpenObserve's /config/dex_login names Dex; root lists custom role fulladmin; ingest streams keep growing; a Dex restart keeps the same signing kid; https://openobserve.lab.orangecluster.nl still redirects an anonymous browser to the proxy's Vault sign-in; Dex's resident memory is recorded in .okf/components/dex.md
  Fails when: any of those curl checks fails, ingest stops, the kid changes across a restart, openobserve.lab answers without the proxy, or the memory figure is missing
