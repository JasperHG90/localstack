---
description: "Make a virtual key for a client that cannot get a Vault token, limit it to named models, and use it."
stale_after: 2027-03-16
sources:
  - resource: deployments/applications/variables.tf
  - resource: deployments/applications/secrets.tf
  - resource: deployments/applications/services/agentgateway/gateway.yaml
---

# How to give a client an agentgateway key

## Introduction

Make a virtual key for a client that cannot ask Vault for a token, such as a
workflow in another repository or a tool with one field for an API key. The
key names the models it may use and nothing else. It does not expire, so use a
Vault token where you can: see
[How to trace an AI agent in a GitHub workflow](trace-an-ai-agent-in-a-github-workflow.md)
and
[How to connect Claude Code to agentgateway](connect-claude-code-to-agentgateway.md).

## Prerequisites

- A `localstack login` session ([CLI login](../reference/cli-login.md)), for
  `just apply` in `deployments/applications/`.
- A client that reaches the lab's edge. A GitHub workflow joins the tailnet
  first, as in
  [How to authenticate a GitHub workflow to the lab](authenticate-a-github-workflow-to-the-lab.md).
- The [`gh` CLI](https://cli.github.com/), if the key goes in a GitHub secret.

## Directions

### Step 1: Add the key

Add an entry to `agentgateway_virtual_keys` in
`deployments/applications/variables.tf`. Name each model, because the key will
be used outside the lab's control:

```hcl
my-repo-ci = ["ollama/deepseek-v4.1-flash"]
```

Apply the root:

```sh
cd deployments/applications && just apply
```

The plan adds one `random_password` and one `vault_kv_secret_v2`, and updates
`nomad_job.agentgateway`. The gateway restarts with the new key.

### Step 2: Hand the key to the client

The key is in Vault at `default/agentgateway/keys/my-repo-ci`. Pipe it to
where it is needed, so it never shows on your screen:

```sh
eval "$(localstack env)"
vault kv get -mount=secret -field=API_KEY default/agentgateway/keys/my-repo-ci \
  | gh secret set LLM_API_KEY --repo JasperHG90/my-repo
```

`gh` answers that it set the secret.

### Step 3: Call the gateway

Send the key as a bearer token, and name the model with its provider prefix.
In a GitHub workflow:

```yaml
      - name: Ask a model
        env:
          LLM_API_KEY: ${{ secrets.LLM_API_KEY }}
        run: |
          curl -sSf https://agentgateway.lab.orangecluster.nl/v1/chat/completions \
            -H "Authorization: Bearer $LLM_API_KEY" \
            -H 'Content-Type: application/json' \
            -d '{"model": "ollama/deepseek-v4.1-flash", "messages": [{"role": "user", "content": "Say hi"}]}'
```

The step prints a chat completion. An OpenAI client takes the base URL
`https://agentgateway.lab.orangecluster.nl/v1` and the key as its API key. A
model the key does not name gets a 403.

## Additional resources

- [LLM gateway reference](../reference/llm-gateway.md): addresses, headers and
  the models each caller may use.
- [GitHub Actions reference](../reference/github-actions.md): lab-auth's
  inputs.
