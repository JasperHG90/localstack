---
description: "Send an AI agent's model calls in a workflow through the lab's gateway with a one-hour Vault token, so each run shows in OpenObserve as one session under its agent."
stale_after: 2027-03-13
sources:
  - resource: .github/actions/agentgateway-agent/action.yml
  - resource: deployments/infrastructure/variables.tf
  - resource: deployments/applications/variables.tf
---

# How to trace an AI agent in a GitHub workflow

## Introduction

Make an AI agent that runs in a GitHub workflow, such as Claude Code, show in
OpenObserve's LLM views. Its model calls go through agentgateway with a Vault
token made for that run, so no key exists anywhere. Each run shows as one
session under an agent named after the workflow's caller entry. Do this once
per workflow file.

## Prerequisites

- The repository's `lab` Environment. See step 1 of
  [How to authenticate a GitHub workflow to the lab](authenticate-a-github-workflow-to-the-lab.md).
- A `localstack login` session ([CLI login](../reference/cli-login.md)), for
  `just apply` in both Terraform roots.
- The [`gh` CLI](https://cli.github.com/), logged in to the repository.
- A workflow with no `pull_request`, `pull_request_target` or
  `pull_request_review_comment` trigger, and a `workflow_dispatch` trigger
  so step 4 can start it.

## Directions

### Step 1: Add the workflow to the caller list

Add an entry to `vault_ci_callers` in
`deployments/infrastructure/variables.tf` with `agentgateway = true`. The
key names the Vault role and the agent:

```hcl
my-repo-claude = {
  repository   = "JasperHG90/my-repo"
  ref          = "refs/heads/main"
  environment  = "lab"
  workflow     = "claude.yaml"
  agentgateway = true
}
```

Use `any_ref = true` instead of `ref` only if the workflow runs on branches
other than `main`: anyone who can push a branch can then get a token. Apply
the root:

```sh
cd deployments/infrastructure && just apply
```

The plan adds the role `my-repo-claude`, the token role
`agentgateway-my-repo-claude` and a policy that reads it.

### Step 2: Name the agent's models

Add the same key to `agentgateway_callers` in
`deployments/applications/variables.tf`, naming each model the agent may
call, never a whole provider:

```hcl
my-repo-claude = ["ollama/deepseek-v4.1-flash"]
```

Check that both roots name the same callers, then apply:

```sh
uv run --directory cli pytest tests/test_agentgateway.py
cd deployments/applications && just apply
```

The plan updates `nomad_job.agentgateway`, and the gateway restarts.

### Step 3: Call lab-auth and agentgateway-agent before the agent

Run the job in the `lab` Environment with `id-token: write`. Log in with the
caller's role, then let `agentgateway-agent` export the token, the gateway's
address and the run's session header:

```yaml
jobs:
  agent:
    runs-on: ubuntu-latest
    environment: lab
    timeout-minutes: 20
    permissions:
      contents: read
      id-token: write
    env:
      CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: '1'
    steps:
      - uses: actions/checkout@v4
      - uses: JasperHG90/localstack/.github/actions/lab-auth@<commit-sha>
        with:
          vault-role: my-repo-claude
      - uses: JasperHG90/localstack/.github/actions/agentgateway-agent@<commit-sha>
        with:
          model: ollama/deepseek-v4.1-flash
      - uses: anthropics/claude-code-action@v1
        with:
          prompt: Summarize this repository in 5 bullets.
          classify_inline_comments: false
          claude_args: --model ollama/deepseek-v4.1-flash
```

Name the model with its `ollama/` prefix, or the gateway refuses it. The token
lasts one hour, so keep `timeout-minutes` under 60. Leave out `anthropic_api_key`: the action
reads `ANTHROPIC_API_KEY` from the environment, and it would send the
input's key to api.anthropic.com to classify comments.

An agent that is not Claude Code reads `AGENTGATEWAY_TOKEN`, calls
`https://agentgateway.lab.orangecluster.nl/v1`, and sends the header
`x-session-id` with the value of
`AGENTGATEWAY_SESSION_ID` on every call.

### Step 4: Run the workflow and find its session

```sh
gh workflow run claude.yaml --repo JasperHG90/my-repo --ref main
gh run watch --repo JasperHG90/my-repo
```

The session id is `github-<run id>-<run attempt>`, the agentgateway-agent step's
`session-id` output. A minute after the run, open OpenObserve's LLM section,
then Sessions, and filter by agent `my-repo-claude`. The run shows as one
session with that id and non-zero tokens. A run that fails at
agentgateway-agent with "Vault refused the agentgateway token" has a role
without `agentgateway`. A 403 from the gateway means step 2 is not applied or
the model is not named there.

## Additional resources

- [How to give a client an agentgateway key](give-a-client-an-agentgateway-key.md):
  for a workflow that cannot log in to Vault.
- [GitHub Actions reference](../reference/github-actions.md#agentgateway-agent):
  the action's inputs and what it exports.
- [Monitoring stack: LLM agents and sessions](../reference/monitoring.md#llm-agents-and-sessions)
- [LLM gateway reference](../reference/llm-gateway.md): the callers and their
  models.
