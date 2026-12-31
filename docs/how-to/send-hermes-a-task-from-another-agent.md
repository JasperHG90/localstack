---
description: "Send Hermes a task over A2A from your machine or another agent, signed in with a Vault token, and read its reply."
stale_after: 2027-03-17
sources:
  - resource: deployments/applications/services/agentgateway/gateway.yaml
  - resource: deployments/applications/services/hermes.hcl
  - resource: deployments/applications/variables.tf
---

# How to send Hermes a task from another agent

## Introduction

Hand Hermes a task from a program instead of a chat. Hermes speaks A2A, a
protocol agents use to send each other tasks, and agentgateway checks who is
calling. A caller gets Hermes's saved memory and its main tools: shell, files,
web, skills and cron. It cannot search your chats with Hermes.

## Prerequisites

- A machine that reaches the lab's edge, on the LAN or the tailnet.
- A caller name that may reach Hermes. `operator` may. To add one, see
  [A2A callers](../reference/llm-gateway.md#hermes-over-a2a).
- The [localstack CLI](install-the-localstack-cli.md) and a `localstack login`
  session as the operator.
- The `vault` command, which [`localstack deps`](../reference/cli-deps.md)
  installs, and `curl` and `jq`.

## Directions

### Step 1: Get a token

```sh
TOKEN=$(VAULT_TOKEN=$(localstack token vault) vault read \
  -address=https://vault.lab.orangecluster.nl \
  -field=token identity/oidc/token/agentgateway-operator)
```

The command prints nothing. With `permission denied`, log in again as the
operator.

### Step 2: Read Hermes's card

The card tells a caller where to send tasks:

```sh
curl -s -H "Authorization: Bearer $TOKEN" \
  https://agentgateway.lab.orangecluster.nl/a2a/hermes/.well-known/agent-card.json \
  | jq '{name, url}'
```

You should see the name `Hermes` and the address
`https://agentgateway.lab.orangecluster.nl/a2a/hermes/`. An A2A client library
needs only this card and the token.

### Step 3: Send a task

```sh
curl -s -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  https://agentgateway.lab.orangecluster.nl/a2a/hermes \
  -d '{"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message":
      {"messageId": "1", "role": "ROLE_USER", "parts": [{"text": "Which day is it?"}]}}}' \
  | jq '.result.task | {contextId, state: .status.state, reply: .artifacts[0].parts[0].text}'
```

You should see `TASK_STATE_COMPLETED` and the reply. The call waits for Hermes
to finish, for up to 570 seconds. A completed task with no reply means Hermes was
still starting: send it again.

### Step 4: Continue the conversation

Put the `contextId` from step 3 beside `messageId` in the next message, and use
a new `messageId`. Without it, Hermes starts a new conversation.

## Additional resources

- [How to ask the lab's agents from a coding
  agent](ask-the-lab-agents-from-a-coding-agent.md): a skill that does these
  steps for Claude Code and opencode.
- [LLM gateway reference](../reference/llm-gateway.md#hermes-over-a2a): the
  methods Hermes's address takes and who may call it.
- [Hermes, the agent gateway](../../.okf/components/hermes.md): how Hermes is
  built.
