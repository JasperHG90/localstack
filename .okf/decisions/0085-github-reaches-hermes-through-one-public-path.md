---
type: decision
title: "ADR 0085: GitHub reaches Hermes through one public path"
description: "Tailscale Funnel publishes one webhook path, so a label on an issue starts a Hermes triage that posts only what the operator approves."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-31T09:55:54Z
status: stable
sources:
  - resource: "deployments/applications/services/hermes/github_triage.py"
  - resource: "bootstrap/roles/tailscale/tasks/main.yml"
related:
  - /decisions/0064-cluster-agents-get-github-credentials-as-github-app-tokens-minted-by-vault.md
  - /decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md
verified:
  - by: human:JasperHG90
    at: 2026-12-31T13:27:37Z
---

# ADR 0085: GitHub reaches Hermes through one public path

## Context

The operator wants to put a label on a GitHub issue and get a triage from Hermes, in every
repository. GitHub is outside the lab, and nothing in the lab was open to the internet.

Strangers can write issues. The text of one can hold instructions for the model that reads it,
and Hermes holds a GitHub token, the operator's mail and a shell.

### Who this affects

The operator, who labels issues and approves drafts. Anyone who opens another path to the
internet, or lets a webhook start a model.

## Decision

The webhook of Hermes's GitHub App sends events to one path that Tailscale Funnel publishes on
firebat. The run that reads an issue can only read that repository and hand in a draft, and the
operator approves each draft on Telegram.

One webhook on the App covers every repository, and the lab gets the event at once. A GitHub
Actions workflow that writes to NATS keeps the lab closed, but each repository needs the workflow
and access to the lab. Asking GitHub every few minutes needs no opening, but it is slow and
grows with each repository.

- Funnel **MUST** publish exact paths only, each behind an exact match in agentgateway.
- A public path **MUST** check a signature with a secret of its own.
- Funnel **MUST NOT** run on a Tailscale version with a known remote fault.
- A run that a webhook starts **MUST** get its tools from a list of allowed ones.
- That run **MUST** have a Hermes profile of its own, without memory, persona or the job's secrets.
- The repository and the issue **MUST** come from the signed event, never from the model.
- Nothing **MUST** reach GitHub before the operator approved that exact text.

## Consequences

### What becomes easier

- A new repository needs only the App and a label.
- Hermes can later take up a ticket from the same event.

### What becomes harder

- The triage cannot use a new tool until someone adds it to the list in `github_triage`.
- Tailscale on firebat now needs updates. Nothing does them by itself.
- After a missed event, the operator removes the label and adds it again.

### Risks we accept

- The internet can now reach a fault in Tailscale, agentgateway or Hermes's signature check, and a
  flood can keep GitHub's events out.
- firebat's tailnet name is in public certificate logs for good, so people can find the path.
- A hostile issue can still shape the draft. The operator is the check, and sees the whole text
  with every link written out. A draft with characters that do not show is refused.
- The approval trusts the operator's Telegram account.

## Revisit when

- A second path has to be public.
- Hermes is to change code or post without a question.
- GitHub can deliver events without a public address.

## Corrections

- 2026-12-31: the public path is superseded by [ADR 0087](0087-github-s-events-reach-hermes-through-lab-auth-and-one-shared-workflow.md).
- 2026-12-31: the rule that the operator approves each text, for commits and pull requests of a build, is superseded by [ADR 0088](0088-hermes-builds-an-approved-plan-in-a-sandbox-of-its-own.md).
