---
type: decision
title: "ADR 0087: GitHub's events reach Hermes through lab-auth and one shared workflow"
description: "A shared workflow joins the tailnet and sends the event to Hermes. One Vault role accepts only that file, for every repository."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-31T20:16:28Z
status: stable
sources:
  - resource: .github/workflows/hermes-event.yaml
  - resource: .github/workflows/hermes.yaml
  - resource: deployments/infrastructure/machine_roles.tf
related:
  - /decisions/0085-github-reaches-hermes-through-one-public-path.md
  - /decisions/0027-ci-reaches-the-lab-through-a-public-lab-auth-action-and-per-caller-vault-roles.md
verified:
  - by: human:JasperHG90
    at: 2026-12-31T22:45:37Z
---

# ADR 0087: GitHub's events reach Hermes through lab-auth and one shared workflow

## Context

A label on a GitHub issue starts a Hermes run. ADR 0085 brought the event in through a public
path with Tailscale Funnel. The operator does not want any part of the lab open to the internet,
and workflows already join the tailnet with `lab-auth`.

ADR 0085 rejected a workflow because each repository would need access of its own. ADR 0027 gives
each workflow its own Vault role, because a role for the owner's repositories would admit every
workflow in them.

### Who this affects

The operator, who adds the label and connects repositories. Anyone who changes
`hermes-event.yaml` or adds a Vault role for GitHub.

## Decision

A shared workflow in this repository, `hermes-event.yaml`, joins the tailnet, reads the signing
key from Vault, and sends GitHub's event to Hermes. Each repository has a short workflow that
calls it. One Vault role serves all of them.

GitHub's token names the called file in `job_workflow_ref`, wherever the caller is. So one role
can cover every repository and still admit one reviewed file.

Funnel needs no file in the repository, but it opens the lab. A Vault role per repository needs a
Terraform change for each one. If agentgateway checked GitHub's token itself, the gateway for all
models would need GitHub's keys to start.

- Nothing in the lab **MUST** be reachable from the internet for this.
- The role **MUST** bind the shared file on `main`, the owner's id, the actor's id and the
  Environment `lab`, each by exact match.
- The role **MUST** read only the key that signs Hermes's events.
- The workflow **MUST NOT** run code or text from the caller or the issue.
- The workflow **MUST** fail when Hermes does not take the event.

## Consequences

### What becomes easier

- A new repository needs one short file, the Environment, the label and the App. Terraform does
  not change.
- A failed event is a red run on GitHub, and the operator can start it again.
- The lab stays closed to the internet. The path of ADR 0085 was never opened.

### What becomes harder

- A repository without the file does nothing with the label.
- An event takes some seconds longer, because a job has to start.
- A change to `hermes-event.yaml` reaches every repository when it is merged.

### Risks we accept

- Whoever can change `main` of this repository can read the signing key, if the operator then
  adds a label. With the key and a way into the tailnet they can forge the operator's label. The
  run can still only read and draft, and nothing reaches GitHub without the operator's approval.
- The key is in the memory of a GitHub runner for a few seconds.

## Revisit when

- Someone other than the operator has to start Hermes.
- Hermes needs events faster than a job can start.

## Supersedes

- The public path of [ADR 0085](0085-github-reaches-hermes-through-one-public-path.md): a workflow on the tailnet brings the event in, so no path has to be public.
- The rule of one Vault role per workflow, for the shared Hermes workflow only, of [ADR 0027](0027-ci-reaches-the-lab-through-a-public-lab-auth-action-and-per-caller-vault-roles.md): the token names the shared file, so one role can serve every repository.
