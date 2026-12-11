---
type: decision
title: "ADR 0055: OpenObserve reaches Bifrost through a loopback forwarder, with OpenFGA keyed"
description: "OpenObserve's default model provider calls Bifrost through a socat forwarder on loopback with ZO_SSRF_ALLOW_LOOPBACK on, so OpenFGA takes a preshared key."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-11T11:32:21Z
status: stable
sources:
  - resource: "deployments/applications/services/openobserve.hcl"
  - resource: "deployments/applications/services/openfga.hcl"
  - resource: "scripts/openobserve_push_providers.sh"
related:
  - /decisions/0045-run-openobserve-enterprise-under-its-free-tier-eula-with-telemetry-on.md
  - /decisions/0046-openobserve-dashboards-are-json-files-in-git-pushed-on-every-apply.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:25Z
---

# ADR 0055: OpenObserve reaches Bifrost through a loopback forwarder, with OpenFGA keyed

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

The operator wants Bifrost as the model provider behind OpenObserve's LLM
judges, scorers and evaluations. OpenObserve Enterprise keeps providers per
org and calls the default one. Its SSRF guard refuses a provider on any private
IP, so Bifrost's LAN address (192.168.2.50) is rejected.
`ZO_SSRF_ALLOWED_CIDRS` does not help, because it covers only send-only
destinations. The guard has two ways out: allow loopback, or turn the checks
off (spike:openobserve-model-provider/1).

Allowing loopback opens every 127.0.0.1 listener on orangepi4a to any user who
can set an outbound URL. One of them was OpenFGA, which stores OpenObserve's
role bindings and had no key.

### Who this affects

The operator, who writes judges and scorers in OpenObserve, and anyone who
changes OpenObserve's or OpenFGA's jobspec on orangepi4a.

## Decision

A socat task in OpenObserve's group forwards 127.0.0.1:18080 to Bifrost.
OpenObserve runs with `ZO_SSRF_ALLOW_LOOPBACK=true`, and its Bifrost provider
points at `http://127.0.0.1:18080/v1`. OpenFGA requires a preshared key from
Vault, which OpenObserve sends (spike:openobserve-model-provider/3). This keeps
the guard on for every address except loopback, and keying OpenFGA closes the
one loopback service a user could write to. `ZO_SKIP_SSRF_CHECKS` was rejected
because it opens the whole LAN to the same users.

- OpenObserve **MUST NOT** run with `ZO_SKIP_SSRF_CHECKS`.
- OpenFGA **MUST** require its preshared key while `ZO_SSRF_ALLOW_LOOPBACK` is
  on.
- A new 127.0.0.1 listener on orangepi4a that accepts writes **MUST** require
  a key or a login.
- The Bifrost key **MUST** come from Vault at apply time and **MUST NOT**
  appear in Terraform config or on a command line.

## Consequences

### What becomes easier

- Judges, scorers, online evaluations and the playground call Bifrost by
  default, and every apply restores the provider.
- Bifrost logs and prices each call on the `openobserve` virtual key.

### What becomes harder

- orangepi4a runs one more task (32 MB). The forwarder's target is the address
  `null_resource.bifrost_ready` polls, so moving Bifrost means changing it
  there.
- OpenFGA can no longer be queried by hand on the node without the key in
  `default/openfga/preshared`.

### Risks we accept

- An editor or admin can reach the other loopback listeners. These are
  OpenFGA's read-only metrics, the resolver, and Alloy's OTLP receivers, which
  take only telemetry those users can already ingest
  (spike:openobserve-model-provider/4).
- The same users can reach Bifrost through the forwarder on 127.0.0.1:18080,
  which the guard blocked before. Bifrost still needs a virtual key for a
  model call and a login for its admin API.
- OpenObserve keeps the Bifrost key in its own database, encrypted. It cannot
  read Vault or a secret reference for provider auth
  (spike:openobserve-model-provider/2).

## Revisit when

- OpenObserve lets the operator allowlist a provider host or CIDR.
- OpenObserve can read provider auth from Vault.
- Bifrost gets a public endpoint OpenObserve could call directly.
