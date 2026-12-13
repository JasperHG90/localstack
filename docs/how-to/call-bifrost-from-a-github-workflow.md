---
description: "Let a GitHub workflow call models through the lab's Bifrost gateway with its own virtual key, joining the tailnet through lab-auth."
stale_after: 2027-03-02
sources:
  - resource: deployments/applications/services.tf
  - resource: .github/actions/lab-auth/action.yml
---

# How to call Bifrost from a GitHub workflow

## Introduction

Let a workflow in one of your repositories call models through Bifrost at
`https://bifrost.lab.orangecluster.nl/v1`, the lab's OpenAI-compatible
gateway. The job joins the tailnet through the lab-auth action and sends its
own virtual key, which names the models it may call and nothing else. Do this
once per repository.

## Prerequisites

- The repository's `lab` Environment. See step 1 of
  [How to authenticate a GitHub workflow to the lab](authenticate-a-github-workflow-to-the-lab.md).
- A `localstack login` session ([CLI login](../reference/cli-login.md)), for
  `just apply` in `deployments/applications/`.
- Bifrost's admin login, in Vault at `default/bifrost/credentials`.
- The [`gh` CLI](https://cli.github.com/), logged in to the repository.
- A workflow with a `workflow_dispatch` trigger, so step 5 can start it.

## Directions

### Step 1: Add a virtual key

In `deployments/applications/services.tf`, add a key beside
`bifrost_virtual_key.kmctl_ci`. Name each model it may call, never `"*"`,
because the key will sit outside Vault:

```hcl
resource "bifrost_virtual_key" "my_repo_ci" {
  name = "my-repo-ci"

  provider_configs = [
    { provider = "ollama", allowed_models = ["deepseek-v4.1-flash"], key_ids = ["*"], weight = 1 }
  ]

  depends_on = [null_resource.bifrost_ready]
}
```

Apply the root:

```sh
cd deployments/applications && just apply
```

The plan adds one `bifrost_virtual_key`.

### Step 2: Put the key in a GitHub secret

Sign in at `https://bifrost.lab.orangecluster.nl` with the admin login,
open **Virtual keys**, and copy the value of `my-repo-ci`. Store it in the
repository:

```sh
gh secret set BIFROST_API_KEY --repo JasperHG90/my-repo
```

`gh` asks for the value, so it stays out of your shell history.

### Step 3: Join the tailnet in the workflow

Run the job in the `lab` Environment with `id-token: write`, and call
lab-auth before the step that calls Bifrost. Leave `vault-role` out: a
tailnet-only join needs no Vault caller entry and works on any branch.

```yaml
jobs:
  ask:
    runs-on: ubuntu-latest
    environment: lab
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: JasperHG90/localstack/.github/actions/lab-auth@<commit-sha>
```

### Step 4: Call Bifrost

Send the key as a bearer token, and name the model with its provider
prefix:

```yaml
      - name: Ask a model
        env:
          BIFROST_API_KEY: ${{ secrets.BIFROST_API_KEY }}
        run: |
          curl -sSf https://bifrost.lab.orangecluster.nl/v1/chat/completions \
            -H "Authorization: Bearer $BIFROST_API_KEY" \
            -H 'Content-Type: application/json' \
            -d '{"model": "ollama/deepseek-v4.1-flash", "messages": [{"role": "user", "content": "Say hi"}]}'
```

An OpenAI client takes the same two values: base URL
`https://bifrost.lab.orangecluster.nl/v1` and the key as its API key.

### Step 5: Run the workflow

```sh
gh workflow run my-workflow.yaml --repo JasperHG90/my-repo --ref main
gh run watch --repo JasperHG90/my-repo
```

The step prints a chat completion. A model the key does not name gets an
error, and a job outside the `lab` Environment fails at lab-auth.

## Additional resources

- [How to trace an AI agent in a GitHub workflow](trace-an-ai-agent-in-a-github-workflow.md):
  the same call with the key read from Vault instead of a GitHub secret, and
  each run shown in OpenObserve as one session. Use it for a new workflow.
- [GitHub Actions reference](../reference/github-actions.md): lab-auth's
  inputs and the kmctl caller.
- [ADR 0035](../../.okf/decisions/0035-lab-auth-can-join-the-tailnet-without-a-vault-login.md):
  why a tailnet-only join holds its key in a GitHub secret.
