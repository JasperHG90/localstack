---
type: plan
title: 'Plan: openobserve-ci-ingest'
description: HAProxy verifies a CI caller's Vault identity token and adds OpenObserve's Basic ingest header, so CI sends traces with no long-lived key.
slug: openobserve-ci-ingest
depends_on: [mlflow-to-openobserve]
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:49:04+00:00'
---

# openobserve-ci-ingest

Relayed from: none

## Intent

Split from `mlflow-to-openobserve` by plan.split; it needs that ticket's
OpenObserve running first. OpenObserve's open-source build takes only a
static Basic ingest key, and kmctl's audit (ADR 0040) must not hold one.
HAProxy (`deployments/infrastructure/services/haproxy.hcl`) gets a trace
ingest route that verifies the caller's Vault identity token (RS256, the
`identity_tokens` key in `deployments/infrastructure/oidc.tf`, rotated every
7 days), its audience and expiry, and only then adds the Basic header itself
and forwards to OpenObserve's OTLP/HTTP endpoint. `vault_ci_callers` in
`deployments/infrastructure/variables.tf` gets a field that mints the
identity-token role and policy for this audience (`machine_roles.tf`). The
kmctl workflow change lives in the kmctl repository. The outcome: a CI token
for the right audience gets its span into OpenObserve, and any other request
gets 401.

## Problems

- P1: A CI caller cannot send traces to OpenObserve without a long-lived ingest key

## Goals

- G1: CI workflows send traces with no long-lived credential reaching CI

## Outcomes

### O1: HAProxy verifies the CI token and adds the ingest header
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/haproxy.hcl`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/machine_roles.tf`, `deployments/infrastructure/variables.tf`, `cli/tests/api/test_haproxy.py`, `cli/tests/fixtures/haproxy_cfg.py`
- checked by: tests on the rendered HAProxy config, and live requests: a right-audience token is accepted, while a missing, expired, wrong-audience or forged token gets 401 and never reaches OpenObserve
- seen by: calling code

## Could invalidate this plan

- HAProxy 3.1 (`haproxy:3.1-alpine`) may not verify an RS256 Vault identity token whose key rotates every 7 days and is published only as JWKS, with audience and expiry checks, and add the Basic header only on success. Then CI ingest needs another design, such as a small verifying proxy.
