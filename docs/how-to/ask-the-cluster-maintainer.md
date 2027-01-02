---
description: "Ask the cluster maintainer what is wrong with the cluster, what its last update check found or what the AI traces show, over A2A through agentgateway."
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
finds go to the model `ollama/deepseek-v4.1-flash:1214`. You can also ask what
the last check for updates found, or start one, and ask what the traces of your
AI agents show.

On your phone, ask Hermes on Telegram instead, such as "what did the maintainer
find?", "let the maintainer check for updates" or "ask the analyst which calls
fail most".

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
can miss something. The last line comes from code, and says what the maintainer
is doing.

### Step 3: Start a check for updates

Send the same request with the text `check`, or with `update` and [a component's
name](../reference/llm-gateway.md#the-cluster-maintainer-over-a2a). You should
see `Started.` at once, and the report on Telegram within 45 minutes. When the
answer starts with `Nothing was started`, it says why.

Another agent sends the same request with its own Vault token, and gets the last
report whatever it writes.

### Step 4: Ask the diagnostician itself

The orchestrator sums up what the diagnostician found. For the whole diagnosis,
with its log lines, send the same request to
`https://agentgateway.lab.orangecluster.nl/a2a/cluster-diagnostician`. You
should see the headings `Cause`, `Evidence` and `Next step`.

### Step 5: Ask the analyst about the AI traces

Ask Hermes in your Telegram chat, for example `Ask the analyst which agent used
the most tokens today`. You should see an answer with numbers and a trace id,
which you can look up in OpenObserve. Hermes refuses this in every other chat,
in scheduled jobs and in turns it starts by itself.

To go on about an answer, write for example `Ask the analyst why that one
failed`. Hermes continues the same conversation with the analyst.

From a terminal, send the same request as in step 4 to
`https://agentgateway.lab.orangecluster.nl/a2a/cluster-analyst`.

Parts of prompts and tool results go to the model named above. The analyst masks
secrets in known formats first.

### Step 6: Tell the analyst which improvement you took

Send it a text such as `I took the second improvement of your last report` or `I
refuse the first one, because that tool is meant to fail there`. It remembers
your decision for later answers. On Telegram, start with `Tell the analyst`:
Hermes passes on only what you ask it to.

### Step 7: Ask the analyst to test an improvement

Send it a text such as `Test your first improvement with an experiment on 5
calls`. You should see the mean score of the old and the new version, how many
calls each score covers, and the id of both experiments. Open an id in
OpenObserve to read the single answers.

When the answer says that a run is still going, ask `What are the scores of
experiment` with its id a few minutes later.

The analyst copies those calls whole, and the copies stay in OpenObserve for
good. The test sends them to a model outside the lab. It plans at most 100 model
calls per run and 300 a day, and OpenObserve can repeat a call that failed. [The
cluster maintainer's
README](../../applications/cluster-maintainer/README.md#experiments) lists all
limits.

## Additional resources

- [How to ask the lab's agents from a coding
  agent](ask-the-lab-agents-from-a-coding-agent.md): a skill that does these
  steps for Claude Code and opencode.
- [LLM gateway
  reference](../reference/llm-gateway.md#the-cluster-maintainer-over-a2a): who
  may call which agent, and the methods they take.
- [The cluster maintainer's
  README](../../applications/cluster-maintainer/README.md): how the
  programs work, and how to run them on your machine.
