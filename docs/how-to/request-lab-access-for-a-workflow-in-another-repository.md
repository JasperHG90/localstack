---
description: "For an agent working in another of the operator's repositories: get one of its GitHub workflows a Vault role, and an OpenViking sync if it needs one, by asking the operator for the right thing."
stale_after: 2027-03-05
sources:
  - resource: .claude/skills/onboard-repo/SKILL.md
  - resource: .github/actions/lab-auth/action.yml
  - resource: .github/actions/openviking-sync/action.yml
---

# How to request lab access for a workflow in another repository

## Introduction

Use this page when you work in another of the operator's repositories, for
example `JasperHG90/kmctl`, and a workflow there needs a Vault token, or
needs to sync folders into OpenViking. You cannot grant that from your
repository: the Vault role and the sync prefix live in `JasperHG90/localstack`.
You send the operator four answers, they run the `onboard-repo` skill in
localstack, and you write the workflow file with what they send back.

## Prerequisites

- A repository owned by `JasperHG90`, with push access to `main`.
- The [`gh` CLI](https://cli.github.com/) logged in to that repository.
- A way to reach the operator, who has a
  [`localstack login`](../reference/cli-login.md) session.

## Directions

### Step 1: Choose the workflow file name

Pick the file name under `.github/workflows/` now, extension included. Use
`openviking-sync.yaml` for a docs sync. The Vault role accepts only this
exact file on `refs/heads/main`, so `openviking-sync.yml` and
`openviking-sync.yaml` are different callers.

Your role key is `<repo>-<file name without extension>`, for example
`kmctl-openviking-sync`. One file gets one role. A repository that already
has a role for another workflow, such as `kmctl-knowledge-audit`, still needs
a new one.

### Step 2: Send the operator the four answers

Send the operator a message in this shape:

```text
Please onboard a workflow with the onboard-repo skill in localstack.
repo:       kmctl
workflow:   openviking-sync.yaml
sync docs:  yes
folders:    docs, .okf
```

Set `sync docs` to `yes` only when the workflow pushes files to OpenViking.
Leave out `folders` to sync `docs` and `.okf`, the default. The operator
creates the repository's `lab` GitHub Environment if it is missing, adds
your role, applies localstack's Terraform and pushes it.

### Step 3: Wait for the role key and a commit SHA

The operator replies with your role key and a commit SHA of
`JasperHG90/localstack`. Do not run the workflow before that: until the role
is applied, the Vault login fails with `Vault refused role <key>`.

### Step 4: Write the workflow

Create `.github/workflows/<workflow>` with the SHA and role key from step 3:

```yaml
name: openviking-sync
on:
  push:
    branches: [main]
    paths: ["docs/**", ".okf/**"]
  workflow_dispatch:

permissions:
  id-token: write
  contents: read

concurrency:
  group: openviking-sync
  cancel-in-progress: false

jobs:
  sync:
    runs-on: ubuntu-latest
    environment: lab
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v4
      - uses: JasperHG90/localstack/.github/actions/lab-auth@<sha>
        with:
          vault-role: kmctl-openviking-sync
      - uses: JasperHG90/localstack/.github/actions/openviking-sync@<sha>
```

For other folders, give the last step `with: folders:` (one folder per
line) and list the same folders in `paths`. Without a docs sync, drop the
last step and the `paths` filter, and put your own steps after lab-auth:
they see `VAULT_ADDR` and `VAULT_TOKEN`.

Keep `environment: lab` and `id-token: write`: the login needs both. Never
add a `pull_request` or `pull_request_target` trigger, which would run a
fork's code with the job's token.

### Step 5: Run it and read the result

Push the file to `main`, then start a run and watch it:

```sh
gh workflow run openviking-sync.yaml --repo JasperHG90/kmctl --ref main
gh run watch --repo JasperHG90/kmctl
```

A good sync step prints one `uploaded JasperHG90/kmctl/<path>` line per file
and ends with `N to upload, 0 to delete, 0 failed`. A failed run names its
cause:

- The Tailscale step fails with a 403: the job does not run in the `lab`
  Environment. Check `environment: lab` in the job, and ask the operator
  whether the repository has a `lab` Environment.
- `Vault refused role <key>`: the file name or the branch differs from what
  you sent in step 2, or the role is not applied yet. Fix the workflow, or
  ask the operator.
- `Vault refused identity token ci-<key>`: the role has no docs sync. Ask
  the operator to onboard it again with `sync docs: yes`.
- `the calling job needs permissions: id-token: write`: add the
  `permissions` block from step 4.

## Additional resources

- [GitHub Actions reference](../reference/github-actions.md): the inputs,
  outputs and Vault role of both actions.
- [How to authenticate a GitHub workflow to the lab](authenticate-a-github-workflow-to-the-lab.md):
  what the operator does in localstack.
- [How to sync repository folders to the ov-sync bucket](sync-repository-folders-to-the-ov-sync-bucket.md):
  the localstack side of a docs sync.
