---
type: decision
title: "ADR 0083: Skills for other repositories ship as APM packages in packages"
description: "A skill that coding agents need outside this repository is an APM package under packages/, which Claude Code and opencode both install."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-31T09:55:47Z
status: stable
sources:
  - resource: "packages/lab-agents"
  - resource: "apm.yml"
related: []
verified:
  - by: human:JasperHG90
    at: 2026-12-31T10:02:12Z
---

# ADR 0083: Skills for other repositories ship as APM packages in packages

## Context

The skill to ask Hermes was a tracked folder in `.claude/skills/`, so only a Claude Code session in
this repository had it. The operator wanted Claude Code and opencode to reach Hermes, the cluster
maintainer and the diagnostician from any project. Both read the same `SKILL.md` format, from
different folders. This repository already installs its own skills with APM, a package manager for
agent skills that knows both folders.

### Who this affects

The operator, on each machine with a coding agent. Anyone who adds a skill here that another
repository needs.

## Decision

Such a skill is an APM package in `packages/`, and this repository installs it from its local path
like any other project. The first one is `packages/lab-agents`.

Rejected:

- **An MCP server in the localstack CLI.** It would give typed inputs and no shell timeout, but
  adds a dependency, and a process in every session, for one request.
- **A plugin for each harness.** The code that sends the message would exist twice.
- **A caller name of its own for coding agents.** The gateway could then limit what they start. It
  needs changes in Vault and Terraform, and the operator chose their own login with a rule to ask
  first.

Requirements:

- A skill meant for other repositories **MUST** be a package under `packages/`, and **MUST NOT** be
  tracked in `.claude/skills/` too.
- A change to a package **MUST** come with the `apm.lock.yaml` that `just kmctl-install` writes.
- A skill that calls the lab's agents with the operator's login **MUST** tell the agent to ask the
  operator before a message that starts, sends, posts, deletes or schedules something.

## Consequences

### What becomes easier

- One command installs the skill for both harnesses, on any machine.
- A skill and the services it calls change in the same commit.

### What becomes harder

- A fresh clone has no `ask-agent` skill until `just kmctl-install` runs.
- An installed copy stays old until someone runs `apm update`.

### Risks we accept

- The rule to ask first is text in a skill. A misled coding agent can still start a check, or have
  Hermes send something, as the operator.

## Revisit when

- A coding agent starts work that the operator did not ask for.
- A skill needs a tool that a script cannot give it.
