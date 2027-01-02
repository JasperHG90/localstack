---
type: decision
title: "ADR 0093: Hermes works under the loop harness, built on the operator's machine"
description: "Hermes works on a repository's tickets with loopctl in its sandbox, and the private harness reaches it from the operator's machine."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2027-01-01T22:09:18Z
status: stable
sources:
  - resource: "applications/hermes-runtime/Dockerfile"
  - resource: "applications/hermes-runtime/justfile"
  - resource: "scripts/fetch_loop_harness.sh"
  - resource: "bootstrap/roles/macos_hermes/tasks/main.yml"
  - resource: "deployments/applications/services/hermes/skills/devops/run-the-loop/SKILL.md"
related:
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0088-hermes-builds-an-approved-plan-in-a-sandbox-of-its-own.md
  - /decisions/0091-a-terraform-list-says-what-hermes-s-sandboxes-may-push-to.md
verified:
  - by: human:JasperHG90
    at: 2027-01-02T01:39:22Z
---

# ADR 0093: Hermes works under the loop harness, built on the operator's machine

## Context

The operator's sessions change code under the loop harness, loopctl: a reviewed plan, signed checks,
green gates and a review before a commit. Hermes changes code too, in its sandbox, and had none of
that. It could not take over a ticket either.

The harness has a plugin for Hermes. Its repository is private and stays so. The sandbox holds no
GitHub token, and CI has no login for that repository.

### Who this affects

The operator, who answers Hermes's questions, and Hermes in every chat and job that commits code.

## Decision

Hermes works under the loop in each repository that has it. The plugin runs in Hermes, and loopctl
runs in the sandbox, where the clones are. Both come from the operator's machine, which fetches one
commit of the harness: `just rebuild` puts loopctl in the image, and `just macbook` copies the
plugin.

This gives Hermes the same gates and the same tickets as the operator's sessions. A token for the
private repository in the image or on the Mac would be one more secret to guard. A public harness is
not what the operator wants. loopctl on the Mac would not see the clones.

- The plugin and loopctl **MUST** be of the same commit.
- The image that holds loopctl **MUST** stay private.
- loopctl in the image **MUST** belong to root, so the model's user cannot change it.
- Hermes **MUST NOT** start when the plugin's files are missing.
- Hermes **MUST** ask the operator before it sets the loop up in a repository.
- Only the chat in Telegram, scheduled jobs and Hermes Desktop **MAY** have loopctl's tools.

## Consequences

### What becomes easier

- The operator hands a ticket to Hermes, or takes one back, through the branch `loop-state`.
- Hermes's commits in such a repository passed the gates and a review.

### What becomes harder

- Hermes cannot commit in a repository whose gates need a tool the sandbox lacks. This repository is
  one. The build of a GitHub issue has no plugin and still can.
- A new release of the harness needs a new image, `just macbook` and an apply.
- Each command in the sandbox takes about 1.2 seconds longer.

### Risks we accept

- The checks are guardrails. A model that means to can go round them. The push proxy and the
  operator's merge are the boundary.
- The model can read the private harness's code in its sandbox.
- A question in Telegram holds up the loop's tools for the other chats, for 15 minutes at most.

## Revisit when

- The harness becomes public, so the image and the playbook can fetch it themselves.
- The sandbox can run this repository's gates.
- Hermes gives a plugin's tools to one chat without holding up the others.
