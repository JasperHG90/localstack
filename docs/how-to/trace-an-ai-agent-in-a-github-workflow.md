---
description: "Send an AI agent's model calls in a workflow through Bifrost with its own key from Vault, so each run shows in OpenObserve as one session under its agent."
stale_after: 2027-03-13
sources:
  - resource: .github/actions/bifrost-agent/action.yml
  - resource: deployments/infrastructure/variables.tf
  - resource: deployments/applications/variables.tf
---

# How to trace an AI agent in a GitHub workflow

## Introduction

Make an AI agent that runs in a GitHub workflow, such as Claude Code, show in
OpenObserve's LLM views. Its model calls go through Bifrost with the
workflow's own virtual key, read from Vault at run time, so no GitHub secret
holds a key. Each run shows as one session under an agent named after the
workflow's caller entry. Do this once per workflow file.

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
`deployments/infrastructure/variables.tf` with `bifrost_agent = true`. The
key names the Vault role and the agent:

```hcl
my-repo-claude = {
  repository    = "JasperHG90/my-repo"
  ref           = "refs/heads/main"
  environment   = "lab"
  workflow      = "claude.yaml"
  bifrost_agent = true
}
```

Use `any_ref = true` instead of `ref` only if the workflow runs on branches
other than `main`: anyone who can push a branch can then read the key. Apply
the root:

```sh
cd deployments/infrastructure && just apply
```

The plan adds the role `my-repo-claude` and the policy
`ci-bifrost-my-repo-claude`.

### Step 2: Add the agent's Bifrost key

Add the same key to `ci_bifrost_agents` in
`deployments/applications/variables.tf`, naming each model the agent may
call, sorted, never `"*"`:

```hcl
my-repo-claude = {
  ollama_models = ["deepseek-v4.1-flash"]
}
```

Check that both roots name the same callers, then apply:

```sh
uv run --directory cli pytest tests/test_ci_bifrost_agents.py
cd deployments/applications && just apply
```

The plan adds `bifrost_virtual_key.ci_agent["my-repo-claude"]` and
`vault_kv_secret_v2.ci_bifrost_key["my-repo-claude"]`.

### Step 3: Call lab-auth and bifrost-agent before the agent

Run the job in the `lab` Environment with `id-token: write`. Log in with the
caller's role, then let `bifrost-agent` export the key, Bifrost's address and
the run's session header:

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
      - uses: JasperHG90/localstack/.github/actions/bifrost-agent@<commit-sha>
        with:
          model: ollama/deepseek-v4.1-flash
      - uses: anthropics/claude-code-action@v1
        with:
          prompt: Summarize this repository in 5 bullets.
          classify_inline_comments: false
          claude_args: --model ollama/deepseek-v4.1-flash
```

Name the model with its `ollama/` prefix, or Bifrost looks for it under a
provider the lab does not run. Leave out `anthropic_api_key`: the action
reads `ANTHROPIC_API_KEY` from the environment, and it would send the
input's key to api.anthropic.com to classify comments.

An agent that is not Claude Code reads `BIFROST_API_KEY`, calls
`https://bifrost.lab.orangecluster.nl/v1`, and sends the header
`x-bf-dim-traceloop.association.properties.session_id` with the value of
`BIFROST_SESSION_ID` on every call.

### Step 4: Run the workflow and find its session

```sh
gh workflow run claude.yaml --repo JasperHG90/my-repo --ref main
gh run watch --repo JasperHG90/my-repo
```

The session id is `github-<run id>-<run attempt>`, the bifrost-agent step's
`session-id` output. A minute after the run, open OpenObserve's LLM section,
then Sessions, and filter by agent `my-repo-claude`. The run shows as one
session with that id and non-zero tokens. A run that fails at bifrost-agent
with "Vault refused the Bifrost key" has a role without `bifrost_agent`, or
step 2 is not applied.

## Additional resources

- [How to call Bifrost from a GitHub workflow](call-bifrost-from-a-github-workflow.md):
  the older way, with the key in a GitHub secret, which kmctl still uses.
- [GitHub Actions reference](../reference/github-actions.md#bifrost-agent):
  the action's inputs and what it exports.
- [Monitoring stack: LLM agents and sessions](../reference/monitoring.md#llm-agents-and-sessions)
- [ADR 0062](../../.okf/decisions/0062-ai-agents-in-github-workflows-are-traced-through-bifrost-with-a-virtual-key-read-from-vault.md):
  why CI agents are traced through Bifrost.
