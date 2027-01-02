---
type: decision
title: "ADR 0088: Hermes builds an approved plan in a sandbox of its own"
description: "After the operator approves the plan, Hermes builds it in a second sandbox, opens a pull request and follows it, and never merges."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-31T21:22:54Z
status: stable
sources:
  - resource: deployments/applications/services/hermes/github_ship.py
  - resource: deployments/applications/services/hermes/ship_profile.yaml
  - resource: deployments/applications/services/hermes-ship-runtime.hcl
  - resource: bootstrap/roles/macos_node/templates/sandbox.yaml.j2
related:
  - /decisions/0085-github-reaches-hermes-through-one-public-path.md
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0080-the-sandbox-pushes-to-github-through-a-proxy-that-holds-the-token.md
verified:
  - by: human:JasperHG90
    at: 2026-12-31T22:45:38Z
---

# ADR 0088: Hermes builds an approved plan in a sandbox of its own

## Context

The operator wants a pull request for a labeled issue, and wants Hermes to go on with it after a
failed check or a comment.

Strangers can write issues. A run that builds one needs a shell with internet, so the text of an
issue can steer it. Hermes's sandbox reaches OpenViking with Hermes's rights and holds files of the
operator's chats.

ADR 0085 lets nothing reach GitHub before the operator approved that exact text. Commits and
answers in a pull request cannot wait for that.

### Who this affects

The operator, who approves plans and merges. Anyone who gives a run of Hermes a shell.

## Decision

`/triage build ID` posts the plan and starts a run in the profile `ship`, whose shell is in a
second sandbox, `hermes-ship-runtime`. Code opens the pull request. Code then asks GitHub each
minute about the pull requests that Hermes opened, and starts a run when a check failed or the
operator wrote something.

That keeps a steered run away from what is private, and asking GitHub needs no way into the lab.

The first sandbox is there already, but holds the operator's files and reaches OpenViking. Sending
comments and checks through the shared workflow would admit actors other than the operator to
Vault.

- A build **MUST** start only after the operator approved its plan.
- The code **MUST NOT** hand a run the issue's text, or a comment of anyone but the operator.
- The run **MUST NOT** get a tool while its terminal is not the second sandbox.
- The second sandbox **MUST NOT** reach OpenViking, the LAN or the first sandbox.
- Hermes **MUST NOT** merge.
- Hermes **MUST** stop after three tries in a row to fix the same check, and tell the operator.
- A commit, a pull request's text and an answer there **MAY** go out unread. The plan's comment on
  the issue **MUST NOT**.

## Consequences

### What becomes easier

- An approved plan becomes a pull request without the operator's computer.

### What becomes harder

- The Mac's VM has a second network with rules of its own. An existing VM needs them by hand.
- The two sandboxes share the VM's 20 GB, and both at their cap do not fit.

### Risks we accept

- The run can look up the public issue by itself and be steered by it. It can then push to any
  `hermes/` branch of a public repository, which can start that repository's workflows.
- Hermes writes in public without the operator reading it first.
- Files stay in the second sandbox, so one build can leave something for the next.
- The log of a failed check goes to the model, with what other programs printed in it.

## Revisit when

- Hermes has to build in private repositories.
- Someone other than the operator has to steer a pull request.

## Supersedes

- The rule that the operator approves each text, for commits and pull requests of a build, of [ADR 0085](0085-github-reaches-hermes-through-one-public-path.md): the operator approves the plan and merges the result.

## Corrections

- 2027-01-01: the first sandbox gets 12 GB, down from 18, so both sandboxes fit at their cap.
- 2027-01-02: the first sandbox gets 8 GB, because forage takes 4 of the VM's 20.
