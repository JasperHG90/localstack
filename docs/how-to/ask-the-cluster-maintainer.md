---
description: "Ask the cluster maintainer what is wrong with the cluster, over A2A through agentgateway, and read its diagnosis."
stale_after: 2027-06-26
sources:
  - resource: deployments/applications/services/agentgateway/gateway.yaml
  - resource: deployments/applications/variables.tf
  - resource: applications/cluster-maintainer
---

# How to ask the cluster maintainer

## Introduction

Ask why something in the cluster is broken and get a cause, the evidence and a
next step. The cluster maintainer reads the logs, the metrics and Nomad's job
state, and changes nothing in the cluster. Your question and the log lines it
finds go to the model `ollama/deepseek-v4.1-flash:1214`.

## Prerequisites

- A machine that reaches the lab's edge, on the LAN or the tailnet.
- The [localstack CLI](install-the-localstack-cli.md) and a `localstack login`
  session as the operator.
- The `vault` command, which [`localstack deps`](../reference/cli-deps.md)
  installs, and `curl` and `jq`.
- The programs on their board. See [How to deploy the cluster
  maintainer](deploy-the-cluster-maintainer.md).

## Directions

### Step 1: Get a token

```sh
TOKEN=$(VAULT_TOKEN=$(localstack token vault) vault read \
  -address=https://vault.lab.orangecluster.nl \
  -field=token identity/oidc/token/agentgateway-operator)
```

The command prints nothing. With `permission denied`, log in again as the
operator.

### Step 2: Ask a question

```sh
curl -s -H "Authorization: Bearer $TOKEN" -H 'A2A-Version: 1.0' \
  -H 'Content-Type: application/json' \
  https://agentgateway.lab.orangecluster.nl/a2a/cluster-maintainer \
  -d '{"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message":
      {"messageId": "1", "role": "ROLE_USER", "parts": [{"text": "Why does openviking restart?"}]}}}' \
  | jq -r '.error // .result.task.artifacts[0].parts[0].text'
```

You should see an answer within two minutes. A question about one job gets a
better answer than "is anything wrong?". Without the `A2A-Version` header the
answer is `this version is not supported`. A 503 means the board or the program
is down.

Check the evidence before you act on it. The answer comes from a model, and it
can miss something.

### Step 3: Ask the diagnostician itself

The orchestrator sums up what the diagnostician found. For the whole diagnosis,
with its log lines, send the same request to
`https://agentgateway.lab.orangecluster.nl/a2a/cluster-diagnostician`. You
should see the headings `Cause`, `Evidence` and `Next step`.

## Additional resources

- [LLM gateway
  reference](../reference/llm-gateway.md#the-cluster-maintainer-over-a2a): who
  may call which agent, and the methods they take.
- [The cluster maintainer's
  README](../../applications/cluster-maintainer/README.md): how the three
  programs work, and how to run them on your machine.
