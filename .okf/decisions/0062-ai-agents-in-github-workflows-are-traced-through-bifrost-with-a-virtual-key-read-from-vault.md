---
type: decision
title: "ADR 0062: AI agents in GitHub workflows are traced through Bifrost with a virtual key read from Vault"
description: "A CI agent calls models through Bifrost with its own virtual key from Vault, so Bifrost's spans trace it and CI sends no OTLP."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-13T06:06:09Z
status: draft
sources:
  - resource: "deployments/infrastructure/machine_roles.tf"
  - resource: "deployments/applications/services.tf"
  - resource: ".github/actions/bifrost-agent/action.yml"
related:
  - /decisions/0027-ci-reaches-the-lab-through-a-public-lab-auth-action-and-per-caller-vault-roles.md
  - /decisions/0035-lab-auth-can-join-the-tailnet-without-a-vault-login.md
  - /decisions/0040-kmctl-s-audit-logs-in-to-vault-on-any-ref-to-mint-its-own-mlflow-token.md
  - /decisions/0061-openobserve-derives-tool-call-spans-with-one-scheduled-sql-pipeline.md
---

# ADR 0062: AI agents in GitHub workflows are traced through Bifrost with a virtual key read from Vault

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

The operator wants AI agents that run in GitHub workflows, such as Claude Code
or kmctl, traced in OpenObserve next to the lab's own agents. The lab's
agents send no telemetry of their own. Bifrost writes one chat span per model
call. OpenObserve takes the agent from the virtual key's name and the session
from the `x-bf-dim-traceloop.association.properties.session_id` header, and
derives tool calls from the same span
([ADR 0061](0061-openobserve-derives-tool-call-spans-with-one-scheduled-sql-pipeline.md)).
The laptop's Claude Code shows up this way. The repo's rule is no
long-lived secret in GitHub.

### Who this affects

The operator, and anyone who adds an AI agent to a workflow in one of the
operator's repositories.

## Decision

A CI agent calls its models through Bifrost with its own virtual key and a
session header, and sends no OTLP. Bifrost's spans already carry what the
LLM views read, so CI needs no ingest path and no ingest credential. The key
stays in Vault, and the job reads it at run time with lab-auth's five-minute
Vault token, through the `bifrost-agent` action.

We rejected OTLP to Alloy over the tailnet, because Alloy's receiver has no
auth and an agent's own telemetry lacks the GenAI span shape the views read.
We rejected OTLP to OpenObserve behind a token-checking HAProxy route,
because it adds a proxy for spans Bifrost already writes. We rejected the
key in a GitHub secret
([ADR 0035](0035-lab-auth-can-join-the-tailnet-without-a-vault-login.md)
does that for kmctl), because it is a long-lived secret in GitHub.

- A CI agent **MUST** have its own `vault_ci_callers` entry with
  `bifrost_agent = true` and a `ci_bifrost_agents` entry of the same name in
  the applications root. The name is the agent OpenObserve shows.
- Its key **MUST NOT** allow `"*"`.
- Its Vault role **MUST** read only `default/ci/<caller>/bifrost`.
- A workflow **SHOULD** use one session id per run.

## Consequences

### What becomes easier

- A workflow's agent shows in the LLM, Sessions and tool-call views with no
  change to Alloy or OpenObserve.
- `claude-ollama.yaml` no longer needs the `OLLAMA_API_KEY` secret.

### What becomes harder

- A CI agent must reach the lab: its job runs lab-auth, so it cannot run on
  `pull_request` (ADR 0027). This workflow also drops
  `pull_request_review_comment`, which runs the branch's copy. Claude Code
  reviews a pull request from an `@claude` comment.
- Adding an agent touches both Terraform roots.
- Only model calls are traced.

### Risks we accept

- The key does not expire. `localstack-claude` is an `any_ref` caller, as
  [ADR 0040](0040-kmctl-s-audit-logs-in-to-vault-on-any-ref-to-mint-its-own-mlflow-token.md)
  allowed for kmctl, so anyone who can push a branch to the repository can
  read it. It reaches only the models it names.
- The `nomad-workloads` policy lets a Nomad job read `default/<job id>/*`,
  so a job named `ci` could read every CI key. None exists.

## Revisit when

- Bifrost can mint short-lived virtual keys.
- An agent must be traced on calls that do not go through Bifrost.
