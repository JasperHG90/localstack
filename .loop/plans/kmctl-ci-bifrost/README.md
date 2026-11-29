---
type: plan
title: 'Plan: kmctl-ci-bifrost'
description: A Bifrost virtual key for kmctl's CI, scoped to three Ollama models, and a tailnet-only mode for lab-auth so a workflow on any branch can reach Bifrost without a Vault role.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T10:22:48+00:00'
slug: kmctl-ci-bifrost
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# kmctl-ci-bifrost

Relayed from: none

## Intent

kmctl's knowledge audit (`knowledge-audit.yml` in JasperHG90/kmctl) calls
Ollama Cloud directly with an Ollama API key. The operator wants it to call
the lab's Bifrost gateway instead, at `https://bifrost.lab.orangecluster.nl/v1`,
with a CI virtual key that allows only three Ollama models:
`deepseek-v4.1-flash`, `inkling-2-small` and `gemma4:31b` (their names in
Ollama Cloud's catalog on 2026-11-29).

Two things are missing. Bifrost has no such key: the applications root
declares `bifrost_virtual_key.hermes`, `.memex`, `.openviking` and `.router`
in `deployments/applications/services.tf`, none scoped this way. And a kmctl
runner cannot reach Bifrost: the edge on `192.168.2.30:443` is reachable only
from the tailnet, and the one way onto it is the lab-auth action
(`.github/actions/lab-auth/action.yml`), whose Vault login step is mandatory.
A Vault role binds one exact `ref` (`vault_jwt_auth_backend_role.github_ci`,
`deployments/infrastructure/machine_roles.tf`), but kmctl runs its audit by
`workflow_dispatch` on each pull request's own branch, so no role can match.

The operator chose to keep the key in a GitHub Actions secret in kmctl, not
in Vault. So this ticket adds `bifrost_virtual_key.kmctl_ci` (one `ollama`
provider config naming the three models; no Vault write, its value is read
from the Bifrost admin UI like the router key's) and makes lab-auth's
`vault-role` input optional: empty skips the Vault login and the job only
joins the tailnet. The tailnet gate is unchanged: the Tailscale identities
trust `environment:lab` on the operator's repositories (ADR 0031), never the
Vault role. kmctl gets a `lab` GitHub Environment, which it lacks today. The
kmctl workflow edit itself belongs to kmctl's own pull request; this ticket
writes the snippet in `docs/reference/github-actions.md`.

How anyone can tell it worked: `terraform plan` on the applications root
adds one virtual key and changes nothing else; after apply, a chat call
through Bifrost with the new key answers for each of the three models and a
fourth model is refused; `cli/tests/test_lab_auth_action.py` pins the
optional input and the skipped login.

## Problems

- P1: Bifrost has no virtual key for kmctl's CI limited to the three Ollama models
- P2: a workflow can join the tailnet only through a Vault login bound to one exact branch, so kmctl's audit on a pull request branch cannot reach Bifrost

## Goals

- G1: kmctl's CI calls its models through the lab's Bifrost gateway instead of Ollama Cloud directly

## Outcomes

### O1: a Bifrost virtual key kmctl-ci allows only deepseek-v4.1-flash, inkling-2-small and gemma4:31b on ollama
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `.okf/components/bifrost.md`, `new:cli/tests/test_bifrost_virtual_keys.py`
- checked by: a test parsing `deployments/applications/services.tf` that asserts the key's provider configs; after apply, chat calls through Bifrost with the key
- seen by: operator

### O2: lab-auth with an empty vault-role joins the tailnet and skips the Vault login
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `.github/actions/lab-auth/action.yml`, `.github/actions/lab-auth/README.md`, `docs/reference/github-actions.md`, `cli/tests/test_lab_auth_action.py`
- checked by: `cli/tests/test_lab_auth_action.py` asserts `vault-role` is optional with an empty default and the login step runs only when it is set
- seen by: calling code

## Could invalidate this plan

- none
