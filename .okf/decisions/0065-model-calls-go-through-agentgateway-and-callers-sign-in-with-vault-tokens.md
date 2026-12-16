---
type: decision
title: "ADR 0065: Model calls go through agentgateway and callers sign in with Vault tokens"
description: "agentgateway replaces Bifrost, and a caller proves who it is with a short-lived Vault token instead of a stored key."
tags: [decision]
generated:
  by: claude-opus/5.5
  at: 2026-12-16T16:43:17Z
status: stable
sources:
  - resource: "deployments/applications/services/agentgateway.hcl"
  - resource: "deployments/applications/services/agentgateway"
  - resource: "deployments/infrastructure/oidc.tf"
  - resource: "deployments/infrastructure/machine_roles.tf"
related:
  - "/proposals/replace-bifrost-with-agentgateway.md"
  - "/prototypes/bifrost-setup-on-agentgateway/README.md"
  - "/prototypes/agentgateway-workload-tokens-model-data-and-tool-calls/README.md"
  - "/decisions/0008-openviking-rerank-goes-through-bifrost.md"
  - "/decisions/0029-bifrost-routes-by-complexity-for-one-virtual-key-and-adds-jev.md"
  - "/decisions/0055-openobserve-reaches-bifrost-through-a-loopback-forwarder-with-openfga-keyed.md"
  - "/decisions/0062-ai-agents-in-github-workflows-are-traced-through-bifrost-with-a-virtual-key-read-from-vault.md"
verified:
  - by: human:JasperHG90
    at: 2026-12-16T19:55:44Z
---

# ADR 0065: Model calls go through agentgateway and callers sign in with Vault tokens

## Context

Every model call in the lab went through Bifrost. Its free build cannot sign
people in through Vault, and it sells single sign-on, roles and guardrails only
in its Enterprise build. Its callers hold virtual keys that never expire, some
made by hand in a database nothing would recreate.

### Who this affects

The operator, the agents on the cluster (Hermes, OpenViking and OpenObserve's
judges), GitHub workflows that run an AI agent, and anyone who adds a new
caller.

## Decision

agentgateway replaces Bifrost as the one model gateway, and a caller
signs in with a Vault identity token. Its free build checks those tokens, signs
people in to its UI through Vault and includes guardrails. We prefer it to
Bifrost behind oauth2-proxy, which fixes only the login, and to Bifrost
Enterprise, which keeps the keys. We switch at once.

- Every caller **MUST** use `https://agentgateway.lab.orangecluster.nl`, jobs on
  the nodes included.
- A caller that can reach Vault **MUST** sign in with an identity token from its
  own `agentgateway-<caller>` role.
- A virtual key **SHOULD** be made only for a caller that cannot use a Vault
  token, and it **MUST** list the models or provider it may use.
- A Nomad job **MUST** get its token through an `llm-token-proxy` sidecar on
  loopback, and **MUST NOT** hold it in its environment.
- A caller's models **MUST** be listed in `agentgateway_callers`.
- A provider's models **SHOULD NOT** be written by hand. The daily sync asks the
  provider.
- The gateway's admin port **MUST** stay off.

## Consequences

### What becomes easier

- Adding a caller is one name in each Terraform root, with no secret to hand
  over or rotate.
- One file holds the config.
- People open the gateway's UI with their own Vault login.

### What becomes harder

- Each job that calls a model carries one more task, 96 MB of memory.
- The gateway depends on Vault: a job cannot refresh its token while Vault is
  down.
- Both roots must name the same callers. A test fails when they differ.
- A dead provider key has no metric of its own. An alert works it out.

### Risks we accept

- All model calls stop when radxa stops, and when HAProxy on firebat does.
- Tokens cross the LAN as plain HTTP from HAProxy to the gateway, and one that
  leaks works for up to a day.
- Any process on a job's node can call its sidecar and use that job's models,
  where Bifrost asked for a key.
- A model Ollama adds can be called at once by every caller allowed `ollama/`.

## Revisit when

- agentgateway moves Vault sign-in or guardrails out of its free build.
- radxa runs short of memory, or the gateway is killed for it.
- Every remaining virtual key belongs to a caller that could reach Vault.
