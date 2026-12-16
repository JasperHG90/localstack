---
description: "Run Claude Code on your machine through the lab's LLM gateway, signed in with a one-day Vault token instead of a key."
stale_after: 2027-03-16
sources:
  - resource: deployments/applications/services/agentgateway/gateway.yaml
  - resource: deployments/applications/variables.tf
  - resource: deployments/infrastructure/identity.tf
---

# How to connect Claude Code to agentgateway

## Introduction

Run Claude Code on your machine with the lab's models. Claude Code asks Vault
for a token that names you and lasts one day, so no key is stored on the
machine. Each launch shows in OpenObserve as one session under the agent
`operator`. Do this once per machine.

## Prerequisites

- A machine that reaches the lab's edge, on the LAN or the tailnet.
- The [localstack CLI](install-the-localstack-cli.md) and a `localstack login`
  session as the operator. Only the operator may get this token.
- The `vault` command, which
  [`localstack deps`](../reference/cli-deps.md) installs.
- `uv`, `jq` and Claude Code on your `PATH`.

## Directions

### Step 1: Check that Vault gives you a token

```sh
VAULT_TOKEN=$(localstack token vault) vault read \
  -address=https://vault.lab.orangecluster.nl \
  -field=token identity/oidc/token/agentgateway-operator | wc -c
```

You should see a number in the hundreds, the length of the token. With
`permission denied`, log in again as the operator.

### Step 2: Point Claude Code at the gateway

Add these settings to `~/.claude/settings.json`. Claude Code runs
`apiKeyHelper` by itself whenever it needs a fresh token:

```json
{
  "apiKeyHelper": "VAULT_TOKEN=$(localstack token vault) vault read -address=https://vault.lab.orangecluster.nl -field=token identity/oidc/token/agentgateway-operator",
  "env": {
    "ANTHROPIC_BASE_URL": "https://agentgateway.lab.orangecluster.nl/anthropic",
    "ANTHROPIC_MODEL": "ollama/deepseek-v4.1-flash",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "ollama/deepseek-v4.1-flash"
  }
}
```

Unset `ANTHROPIC_API_KEY` and `ANTHROPIC_AUTH_TOKEN` in your shell, because
Claude Code prefers them to the helper. Name a model with its provider prefix.
The gateway refuses `sonnet` and `opus`.

### Step 3: Launch Claude Code and find the session

```sh
claude -p "Say hi"
```

You should see a reply. A 403 means the token or the model was refused: run
step 1 again and check the model's prefix. After a minute, open the LLM
section's Sessions view in OpenObserve and filter by the agent `operator`. The
launch shows as one session with non-zero tokens.

## Additional resources

- [How to give a client an agentgateway key](give-a-client-an-agentgateway-key.md),
  for a client that cannot ask Vault for a token.
- [LLM gateway reference](../reference/llm-gateway.md): addresses, callers and
  the models each may use.
