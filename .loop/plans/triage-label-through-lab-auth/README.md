---
type: plan
title: 'Plan: triage-label-through-lab-auth'
description: "The label Hermes on an issue starts the triage through a GitHub workflow that joins the tailnet with lab-auth, and nothing of the lab is public."
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:06:54+00:00'
slug: triage-label-through-lab-auth
epic: null
depends_on: [hermes-triages-github-issues]
priority: null
schema_version: '2.0'
---

# triage-label-through-lab-auth

Relayed from: none

## Intent

The operator does not want any part of the lab open to the internet. They asked for the label's event
to come through `lab-auth`, as every other workflow does. ADR 0085 chose Tailscale Funnel and the
webhook of the GitHub App instead. Funnel was never turned on, so nothing has to be closed.

A shared workflow in localstack, `new:.github/workflows/hermes-event.yaml`, runs when the operator adds
the label. It joins the tailnet with `lab-auth`, signs the event with the triage's secret and posts it
to `https://agentgateway.lab.orangecluster.nl/webhooks/github-triage`. The route, Hermes's filters and
its signature check stay as they are. A repository needs one short workflow that calls the shared one.
localstack gets it here: `new:.github/workflows/hermes.yaml`.

One Vault role covers all repositories. It binds on GitHub's own claims: the operator's account id as
owner and as actor, the Environment `lab`, and the shared workflow's file on `main` in
`job_workflow_ref`. Its policy reads one secret, the triage's. So another workflow, a changed copy on a
branch, a fork, or a label from someone else gets nothing. The claims and the way in were tried from
another repository (spike:triage-label-through-lab-auth/1).

The Funnel tasks leave the Tailscale role, the how-to for turning it on goes, and a new decision record
replaces ADR 0085.

It works when the operator adds the label to an issue in localstack and in one other repository, and a
draft of each arrives on Telegram.

Rejected: agentgateway checking GitHub's token itself. No secret would reach the runner, but the LLM
gateway would then depend on GitHub's keys at its start, and Hermes's route would need another kind of
signature.

Not here: building the change and following the pull request (stub hermes-ships-an-issue).

## Problems

- P1: The label's event can only reach Hermes through a path that is open to the internet, which the operator does not want.

## Goals

- G1: The label works from any repository of the operator while the lab stays closed.

## Outcomes

### O1: The label on an issue reaches Hermes through a workflow that joins the tailnet
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:.github/workflows/hermes-event.yaml`, `new:.github/workflows/hermes.yaml`, `deployments/infrastructure/machine_roles.tf`, `docs/how-to/hand-a-github-issue-to-hermes.md`, `docs/reference/github-actions.md`
- checked by: tests that run the workflow's script against a fake Vault and gateway, a test of the role's claims, and a live label in two repositories
- seen by: operator

### O2: The repository no longer opens a public path
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `bootstrap/roles/tailscale/tasks/main.yml`, `bootstrap/playbooks/configure_tailscale.yml`, `docs/how-to/turn-on-github-triage.md`, `docs/reference/edge-routes.md`, `.okf/components/tailscale-subnet-router.md`, `.okf/components/agentgateway.md`, `.okf/components/hermes.md`, `.okf/decisions/0085-github-reaches-hermes-through-one-public-path.md`
- checked by: a test that nothing in bootstrap or deployments uses Funnel
- seen by: operator

## Could invalidate this plan

- R1: A shared workflow that another repository calls cannot join the tailnet, or its token does not name the shared file and the person. It can, and it does: spike:triage-label-through-lab-auth/1.
