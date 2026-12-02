---
type: plan
title: 'Plan: live-names-from-tfvars'
description: Read the live Bifrost provider key, its Vault secret and the Grafana-excluded key names from untracked prod.tfvars variables, so the scrubbed public repo plans zero change to the cluster.
tags:
- plan
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T10:32:04+00:00'
slug: live-names-from-tfvars
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# live-names-from-tfvars

Relayed from: none

## Intent

The history scrub (operator-approved, 2026-12-02) replaced client and
employer names in tracked files with neutral words. Four of those spots name
live objects the operator will not rename: a Bifrost provider key, its env var
and its Vault secret path in `deployments/applications/services.tf` and
`deployments/applications/services/bifrost.hcl`, and the two hand-made
Bifrost keys the Grafana rule and dashboard exclude
(`deployments/infrastructure/services/grafana/alert-rules.yaml`,
`deployments/infrastructure/services/grafana/bifrost.json`). As committed now,
an apply would point Bifrost at a secret that does not exist and stop
excluding the two keys.

Change (operator, 2026-12-02: the provider key's name is fine to keep public;
no change to the cluster): the applications root gets the provider key, its
env var and its Vault path back exactly as they were before the scrub, so
`deployments/applications/services.tf` and
`deployments/applications/services/bifrost.hcl` match their pre-scrub text.
The infrastructure root swaps a placeholder in the two Grafana files for a
variable `bifrost_unmonitored_keys` with `replace()`, so the rendered files
match their pre-scrub text while the client names live only in the
git-ignored vars/prod.tfvars; the `.example` file shows the variable with a
neutral sample value.

It worked when `terraform plan` in both roots shows no change to
`nomad_job.bifrost` or the Grafana job, beside the always-run firewall rules.

## Problems

- P1: After the scrub the tracked config names Bifrost and Grafana objects that do not exist, so an apply would break Bifrost and change alerting.

## Goals

- G1: The public repo carries no client or employer name and still plans zero change to the live cluster.

## Outcomes

### O1: Live names come from untracked tfvars and both roots plan no change to Bifrost or Grafana
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/applications/services/bifrost.hcl`, `deployments/infrastructure/variables.tf`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/services/grafana/alert-rules.yaml`, `deployments/infrastructure/services/grafana/bifrost.json`, `deployments/infrastructure/vars/prod.tfvars.example`
- checked by: `scripts/tf_validate.sh`, the CLI suite, and `terraform plan` in both roots showing no change to nomad_job.bifrost or the Grafana job
- seen by: operator

## Could invalidate this plan

- none
