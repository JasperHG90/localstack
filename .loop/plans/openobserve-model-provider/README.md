---
type: plan
title: 'Plan: openobserve-model-provider'
description: Register Bifrost as OpenObserve's default model provider for LLM judges, scorers and evaluations, with the key from Vault.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:05:47+00:00'
slug: openobserve-model-provider
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-model-provider

Relayed from: none

## Intent

The operator wants Bifrost as the model provider behind OpenObserve's LLM
judges, scorers, online evaluations and playground, with
ollama/deepseek-v4.1-flash as the default model and the key from Vault. The
earlier ticket openobserve-bifrost-llm read this as the o2-ai chat agent; that
agent is being turned off separately. The org-level providers API this ticket
uses exists in the live build: `GET /api/default/providers` answers
`{"list":[]}` and `/config` reports enterprise commit 511456cd.

Two facts from the spikes shape the design. OpenObserve's SSRF guard refuses a
provider on a private IP, and `ZO_SSRF_ALLOWED_CIDRS` does not cover providers;
a loopback endpoint passes with `ZO_SSRF_ALLOW_LOOPBACK=true`
(spike:openobserve-model-provider/1). And a provider's auth is a literal
`api_key`, encrypted in OpenObserve's database: there is no secret reference
or Vault setting (spike:openobserve-model-provider/2).

So:

- `deployments/applications/services/openobserve.hcl` gains a socat sidecar
  task that listens on 127.0.0.1:18080 on orangepi4a and forwards to Bifrost,
  at the endpoint `null_resource.bifrost_ready` already polls in
  `deployments/applications/services.tf`, and sets
  `ZO_SSRF_ALLOW_LOOPBACK = "true"`. (Building found that the deploy token's
  Consul policy reads only seaweedfs and postgres-db, so a
  `data "consul_service" "bifrost"` lookup comes back empty. Widening that
  policy is an Ansible bootstrap step. Bifrost is pinned to radxa at that
  address anyway.)
- `new:deployments/applications/openobserve/providers/bifrost.json` holds the
  provider: type `openai`, default and only model
  `ollama/deepseek-v4.1-flash`, `isDefault: true`. No key, no endpoint.
- `new:scripts/openobserve_push_providers.sh` runs from a `terraform_data` on
  every apply, like the dashboards, alerts and gen_ai pushes. It finds each
  provider by name, POSTs a missing one and PUTs an existing one, adding the
  loopback endpoint and the key it reads from Vault. The key goes in a body
  file, never on a command line. It PUTs every run because OpenObserve masks
  the key, so a rotated key cannot be detected any other way.
- `deployments/applications/secrets.tf` writes the `openobserve` Bifrost
  virtual key (which already allows only ollama/deepseek-v4.1-flash) to
  `default/openobserve/bifrost`, a path this ticket owns, so turning the o2-ai
  agent's secrets off later cannot break the provider.
- `ZO_SSRF_ALLOW_LOOPBACK` opens every 127.0.0.1 listener on orangepi4a to
  any OpenObserve user who can set an outbound URL. One of them is OpenFGA,
  which has no key today because only the node reaches it. So OpenFGA gets a
  preshared key: `deployments/applications/secrets.tf` generates it and writes
  it under both jobs' Vault prefixes (`default/openfga/` and
  `default/openobserve/`).
  `deployments/applications/services/openfga.hcl` sets
  `OPENFGA_AUTHN_METHOD=preshared` with the key from a Vault template, and
  OpenObserve sends it with `O2_OPENFGA_AUTH_METHOD=api_token` and
  `O2_OPENFGA_API_TOKEN` (spike:openobserve-model-provider/3). The other
  loopback listeners give a user no write path they lack today
  (spike:openobserve-model-provider/4).
  The forwarder and the loopback setting need the key first, so O1 needs O3.
- `new:cli/tests/test_openobserve_providers.py` runs the script against a fake
  OpenObserve and checks the file, the Terraform and the jobspec.
- A draft decision record for the loopback forwarder and
  `ZO_SSRF_ALLOW_LOOPBACK`, which it chose over `ZO_SKIP_SSRF_CHECKS`. Updates
  to `.okf/components/openobserve.md` and a how-to page for writing a judge
  template that names its `score` and `reasoning` keys, because
  deepseek-v4.1-flash does not follow OpenObserve's strict JSON schema on its
  own.

The outcome that shows it worked: after the apply, `GET
/api/default/providers` lists `Bifrost` as the default; one LLM-judge
`POST /api/default/scorers/test` returns a numeric score; Bifrost's logs show
the call on the `openobserve` key as ollama/deepseek-v4.1-flash.

## Problems

- P1: OpenObserve has no model provider, so its LLM judges, scorers and evaluations have nothing to call
- P2: OpenObserve's SSRF guard refuses a provider on Bifrost's LAN address
- P3: OpenFGA's loopback API has no key, so allowing loopback URLs in OpenObserve would let its users rewrite role bindings

## Goals

- G1: OpenObserve's LLM features call Bifrost by default, as ollama/deepseek-v4.1-flash on the openobserve key from Vault, and every apply restores that
- G2: Reaching Bifrost over loopback gives no OpenObserve user a new write path on orangepi4a

## Outcomes

### O1: OpenObserve reaches Bifrost through a loopback forwarder its SSRF guard allows
- kind: support
- goal: G1
- fixes: P2
- needs: O3
- touches: `deployments/applications/services/openobserve.hcl`, `deployments/applications/services.tf`
- checked by: tests on the rendered jobspec, and a live provider test call after the apply
- seen by: nobody

### O3: OpenFGA refuses calls without a preshared key, which OpenObserve sends
- kind: support
- goal: G2
- fixes: P3
- needs: none
- touches: `deployments/applications/services/openfga.hcl`, `deployments/applications/services/openobserve.hcl`, `deployments/applications/secrets.tf`, `deployments/applications/services.tf`
- checked by: tests on both jobspecs and the secrets, and live: OpenFGA's /stores answers 401 without the key on the node while OpenObserve serves logins
- seen by: nobody

### O2: Every apply registers Bifrost as OpenObserve's default provider with the key from Vault
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1, O3
- touches: `new:deployments/applications/openobserve/providers/bifrost.json`, `new:scripts/openobserve_push_providers.sh`, `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `new:cli/tests/test_openobserve_providers.py`
- checked by: the push script against a fake OpenObserve in `new:cli/tests/test_openobserve_providers.py`, and live: the provider lists as default, one judge run scores, Bifrost logs the call on the openobserve key
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve at the production digest might refuse Bifrost as a provider, or its judge might not score through Bifrost on the openobserve key. Settled by spike:openobserve-model-provider/1: a LAN endpoint is refused by the SSRF guard, a loopback forwarder with `ZO_SSRF_ALLOW_LOOPBACK=true` is accepted, and a judge with a numeric score config scored 3 of 3 times once its template named the output keys.
- R2: If OpenObserve could read provider auth from Vault or a secret reference, pasting the key through the API would be the wrong design. Settled by spike:openobserve-model-provider/2: auth is a literal `api_key` and OpenObserve has no Vault setting.
- R3: The loopback setting would expose OpenFGA's keyless API to OpenObserve users (plan review round 1, p1). Settled by spike:openobserve-model-provider/3: OpenFGA v1.23.0 with a preshared key refuses keyless calls and keeps /healthz open, and OpenObserve at the production digest authenticates with `O2_OPENFGA_AUTH_METHOD=api_token`.
- R4: Another loopback listener on orangepi4a might give OpenObserve users a write path they lack today. Settled by spike:openobserve-model-provider/4: the listeners bound to all addresses each need a login (Nomad, Consul, oauth2-proxy, ov-dash, OpenObserve) or serve only reads (node_exporter, Alloy's UI), and with OpenFGA keyed, the 127.0.0.1 listeners left are OpenFGA's read-only metrics, Alloy's OTLP receivers (ingest an editor already has) and the resolver.
