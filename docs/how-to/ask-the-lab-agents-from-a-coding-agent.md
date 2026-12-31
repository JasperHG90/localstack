---
description: "Give Claude Code or opencode a skill to ask Hermes, the cluster maintainer and the cluster diagnostician, in every project on your machine."
stale_after: 2027-06-30
sources:
  - resource: packages/lab-agents/apm.yml
  - resource: packages/lab-agents/.apm/skills/ask-agent/SKILL.md
  - resource: packages/lab-agents/.apm/skills/ask-agent/ask_agent.py
---

# How to ask the lab's agents from a coding agent

## Introduction

Install the `ask-agent` skill, and Claude Code or opencode can ask Hermes, the
cluster maintainer or the cluster diagnostician for you, in any project. The
coding agent speaks with your login, so the lab's agents act as if you asked.
The skill tells it to ask you before it starts a check or an update, or makes
Hermes send, post, delete or schedule something. Nothing enforces that.

A clone of this repository already has the skill for Claude Code, after
`just kmctl-install`.

## Prerequisites

- A machine that reaches the lab's edge, on the LAN or the tailnet.
- The [localstack CLI](install-the-localstack-cli.md) and a `localstack login`
  session as the operator.
- The `vault` command, which [`localstack deps`](../reference/cli-deps.md)
  installs, and `python3`.
- [uv](https://docs.astral.sh/uv/getting-started/installation/), which runs APM,
  the package manager that installs the skill.

## Directions

### Step 1: Install the skill

```sh
uvx --from apm-cli==0.39.3 apm install --global --target claude,opencode \
  JasperHG90/localstack/packages/lab-agents
```

Name only `claude` or only `opencode` if you use one of them. You should see
`1 skill(s) integrated`. For one project instead of all of them, run it in that
project's folder without `--global`.

### Step 2: Ask an agent

Start a new session of your coding agent and type:

```text
Ask the cluster diagnostician if anything is unhealthy right now.
```

You should see the coding agent run `ask_agent.py`, and an answer within two
minutes. If it says `gave no token`, run `localstack login` again.

### Step 3: Update the skill

```sh
uvx --from apm-cli==0.39.3 apm update --global --yes
```

This updates every package you installed with APM for your user, to the newest
commit unless you pinned one.

## Additional resources

- [LLM gateway reference](../reference/llm-gateway.md#hermes-over-a2a): who may
  call which agent, and what each one answers.
- [How to ask the cluster maintainer](ask-the-cluster-maintainer.md) and [How to
  send Hermes a task from another
  agent](send-hermes-a-task-from-another-agent.md): the same requests with
  `curl`.
