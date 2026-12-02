---
description: "Send a GitHub workflow's OpenTelemetry traces to MLflow with a one-hour Vault identity token it mints on each run, with no stored secret."
stale_after: 2027-03-02
sources:
  - resource: deployments/infrastructure/variables.tf
  - resource: deployments/infrastructure/machine_roles.tf
  - resource: deployments/infrastructure/oidc.tf
  - resource: deployments/applications/services/mlflow.hcl
---

# How to trace a GitHub workflow in MLflow

## Introduction

Send the OpenTelemetry traces a workflow's job makes to MLflow at
`https://mlflow.lab.orangecluster.nl`, with nothing stored in GitHub and
nothing set up in MLflow. Each run logs in to Vault, mints a one-hour MLflow
token, and finds or creates its experiment. MLflow creates the token's user
on its first request and ties it to the workflow's Vault login. Do this once
per workflow file.

## Prerequisites

- The repository's `lab` Environment and the lab-auth action. See
  [How to authenticate a GitHub workflow to the lab](authenticate-a-github-workflow-to-the-lab.md).
- A workflow with a `workflow_dispatch` trigger, so step 5 can start it.
- A job that exports spans with the OpenTelemetry SDK's OTLP/HTTP exporter,
  which reads `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` and
  `OTEL_EXPORTER_OTLP_HEADERS`.
- A `localstack login` session ([CLI login](../reference/cli-login.md)), for
  `just apply` in `deployments/infrastructure/`.
- The [`gh` CLI](https://cli.github.com/), logged in to the repository.

## Directions

### Step 1: Add the workflow as a Vault caller

Add an entry to `vault_ci_callers` in
`deployments/infrastructure/variables.tf`. `mlflow_user` is the MLflow user
the run signs in as, one per workflow:

```hcl
my-repo-audit = {
  repository  = "JasperHG90/my-repo"
  any_ref     = true
  environment = "lab"
  workflow    = "audit.yml"
  mlflow_user = "my-repo-ci@mlflow.lab"
}
```

`any_ref = true` lets the workflow log in from any branch, which a job that
runs on pull requests needs. A workflow that runs only on `main` sets
`ref = "refs/heads/main"` instead. Apply the root and check both roles exist:

```sh
cd deployments/infrastructure && just apply
vault read auth/jwt-github/role/my-repo-audit
vault read identity/oidc/role/ci-mlflow-my-repo-audit
```

The first shows `bound_claims_type` `glob` and no `ref`. The second shows
`ttl` `1h` and your `mlflow_user` in its template.

### Step 2: Log in to Vault in the workflow

Give lab-auth the caller's key as `vault-role`:

```yaml
      - uses: JasperHG90/localstack/.github/actions/lab-auth@<commit-sha>
        with:
          vault-role: my-repo-audit
```

Later steps see `VAULT_ADDR` and `VAULT_TOKEN`. The Vault token lasts five
minutes, so put the next step straight after this one.

### Step 3: Mint the MLflow token and pick the experiment

Add this step after lab-auth. It masks the token in the log, looks the
experiment up by name, creates it on the first run, and hands both to later
steps:

```yaml
      - name: Get an MLflow token
        env:
          ROLE: ci-mlflow-my-repo-audit
          EXPERIMENT: my-repo-audit
        run: |
          set -euo pipefail
          mlflow=https://mlflow.lab.orangecluster.nl
          token=$(curl -sSf -H "X-Vault-Token: $VAULT_TOKEN" \
            "$VAULT_ADDR/v1/identity/oidc/token/$ROLE" | jq -r .data.token)
          echo "::add-mask::$token"
          id=$(curl -sS -H "Authorization: Bearer $token" \
            "$mlflow/api/2.0/mlflow/experiments/get-by-name?experiment_name=$EXPERIMENT" \
            | jq -r '.experiment.experiment_id // empty')
          if [ -z "$id" ]; then
            id=$(curl -sSf -H "Authorization: Bearer $token" -H 'Content-Type: application/json' \
              -d "{\"name\": \"$EXPERIMENT\"}" "$mlflow/api/2.0/mlflow/experiments/create" \
              | jq -r .experiment_id)
          fi
          echo "OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20$token,x-mlflow-experiment-id=$id" >> "$GITHUB_ENV"
```

The exporter URL-decodes header values, so `%20` arrives as the space after
`Bearer`. The experiment's creator owns it, so the run's user can write to
it, and to any other experiment it creates, but to no one else's.

### Step 4: Point the exporter at MLflow

Set the endpoint as a repository variable:

```sh
gh variable set OTEL_EXPORTER_OTLP_TRACES_ENDPOINT \
  --body https://mlflow.lab.orangecluster.nl/v1/traces --repo JasperHG90/my-repo
```

In the step that runs the traced code, pass the variable and leave
`OTEL_EXPORTER_OTLP_HEADERS` out of its `env:`, because a step's own `env:`
hides the value step 3 wrote. Drop the Vault token there too, since the code
needs only the header:

```yaml
      - name: Run the agent
        env:
          OTEL_EXPORTER_OTLP_TRACES_ENDPOINT: ${{ vars.OTEL_EXPORTER_OTLP_TRACES_ENDPOINT }}
        run: |
          unset VAULT_TOKEN
          ./run-the-agent.sh
```

### Step 5: Run the workflow and read the trace

```sh
gh workflow run audit.yml --repo JasperHG90/my-repo --ref my-branch
gh run watch --repo JasperHG90/my-repo
```

Open `https://mlflow.lab.orangecluster.nl`, select the experiment and open
its **Traces** tab. You should see the run's spans. The exporter logs
`Failed to export spans batch code: 403` when the experiment id belongs to an
experiment the user does not own, and `401` when the token has expired or a
second workflow claims the same `mlflow_user`.

## Additional resources

- [How to call Bifrost from a GitHub workflow](call-bifrost-from-a-github-workflow.md):
  call models from the same job.
- [How to send traces to MLflow](send-traces-to-mlflow.md): the same from an
  app, with a personal access token.
- [GitHub Actions reference](../reference/github-actions.md): the
  `any_ref` and `mlflow_user` fields and kmctl's caller.
- [ADR 0040](../../.okf/decisions/0040-kmctl-s-audit-logs-in-to-vault-on-any-ref-to-mint-its-own-mlflow-token.md):
  why the token comes from Vault and who can get it.
