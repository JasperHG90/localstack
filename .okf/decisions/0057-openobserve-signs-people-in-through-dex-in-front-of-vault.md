---
type: decision
title: "ADR 0057: OpenObserve signs people in through Dex in front of Vault"
description: "OpenObserve signs people in through a Dex job on Postgres in front of Vault, and Vault group fulladmin maps to its full-admin role."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-11T12:53:52Z
status: stable
sources:
  - resource: "deployments/applications/services/dex.hcl"
  - resource: "deployments/applications/services/dex/config.yaml"
  - resource: "deployments/applications/services/openobserve.hcl"
  - resource: "deployments/infrastructure/oidc.tf"
related:
  - /decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md
  - /decisions/0045-run-openobserve-enterprise-under-its-free-tier-eula-with-telemetry-on.md
  - /decisions/0056-a-json-or-yaml-document-lives-in-its-own-file-loaded-and-decoded-by-terraform.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T18:07:26Z
---

# ADR 0057: OpenObserve signs people in through Dex in front of Vault

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

A browser reaching OpenObserve passed two logins: Vault through
`oauth2-proxy-openobserve`, then OpenObserve's root user. The operator asked
on 2026-12-11 why the proxy was still there. OpenObserve Enterprise's only
single sign-on is `O2_DEX_*`. Pointed straight at Vault it fails, because it
decodes the access token as a JWT and Vault's is an opaque `hvb.` token
(spike:openobserve-enterprise/3 and 4). Its group mapping reaches only
custom roles, never the built-in admin (spike:openobserve-enterprise/10).

### Who this affects

The operator, who signs in to OpenObserve, and anyone who changes Vault's
OIDC clients, the edge or OpenObserve's jobspec.

## Decision

A Dex job in the applications root signs people in through Vault's `lab`
provider and hands OpenObserve JWTs. Vault group `fulladmin` maps to an
OpenObserve custom role of the same name with every permission. Dex is the
smallest thing that turns Vault's sign-in into tokens OpenObserve accepts,
and it works end to end (spike:openobserve-enterprise/5 and 11,
spike:openobserve-dex-signin/1). We rejected pointing OpenObserve at Vault,
which fails on the opaque token, and keeping the proxy with OpenObserve's own
password, which is the two logins this replaces.

- Dex **MUST** store its state in Postgres. Memory storage makes a new
  signing key on every restart, and OpenObserve keeps the old key set cached
  for hours.
- Dex's issuer **MUST** be the public `https://dex.lab.orangecluster.nl/dex`,
  because OpenObserve uses one URL for the browser and for its own calls.
- OpenObserve **MUST** keep `O2_DEX_NATIVE_LOGIN_ENABLED`, so the root user
  and the ingest tokens never depend on Dex.
- Dex's config file **MUST NOT** hold a secret. It reads them from its
  environment, which the jobspec fills from Vault.
- The proxy **MUST** stay in front of OpenObserve until the operator has
  signed in through Dex in a browser and said so. The loop ticket
  `openobserve-proxy-removal` removes it after that.

## Consequences

### What becomes easier

- One Vault sign-in reaches OpenObserve once the proxy goes.
- Admin rights in OpenObserve follow a Vault group that Terraform manages.
- A second app that speaks only plain OIDC can become another client of the
  same Dex.

### What becomes harder

- Sign-in depends on one more job (on ubuntu) and its database.
- OpenObserve calls Dex through the edge, so an edge outage also stops
  sign-in for sessions that are already open once their token needs a check.

### Risks we accept

- OpenObserve never refetches Dex's keys on an unknown key. If the `dex`
  database is lost, sign-in fails until OpenObserve restarts.
- A sign-in in the two minutes after Dex's six-hourly key rotation can fail
  once, if OpenObserve fetched the keys just before it
  (spike:openobserve-enterprise/11).

## Revisit when

- OpenObserve accepts an opaque access token or reads claims from the ID
  token, so it can use Vault directly.
- Vault learns to issue JWT access tokens.
