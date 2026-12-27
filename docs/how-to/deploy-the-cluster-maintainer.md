---
description: "Put the cluster maintainer on its RISC-V board, or update it there, with its credentials and its routes in agentgateway."
stale_after: 2027-06-26
sources:
  - resource: bootstrap/playbooks/configure_cluster_maintainer.yml
  - resource: bootstrap/inventory/riscv_board.ini
  - resource: applications/cluster-maintainer/compose.board.yaml
  - resource: deployments/applications/secrets.tf
---

# How to deploy the cluster maintainer

## Introduction

Install the cluster maintainer on the Orange Pi RV2, or bring it up to date. Do
this after a change to the programs, to their credentials, or to a new board.
The board has no Nomad, so one playbook does the work.

## Prerequisites

- The board at `192.168.2.48` with Ubuntu 24.04, reachable with the key in
  `.ssh/id_rsa`, and `sudo` without a password for the user `orangepi`.
- Docker, `just` and Ansible on your machine. The [dev
  container](../../README.md#local-dev-container) has them.
- The [localstack CLI](install-the-localstack-cli.md) and a `localstack login`
  session as the operator.
- Both Terraform roots initialized, as the
  [README](../../README.md#getting-started) describes.

## Directions

### Step 1: Create the credentials and the routes

From the repository root, apply the infrastructure root, then the applications
root:

```sh
just --justfile deployments/infrastructure/justfile \
  --working-directory deployments/infrastructure apply
just --justfile deployments/applications/justfile \
  --working-directory deployments/applications apply
```

Read each plan before you accept it. Skip this step when only the programs
changed. A change to a route or a key restarts agentgateway, so model calls fail
for up to a minute.

### Step 2: Store a GitHub token

The maintainer program files issues and draft pull requests, and stays off until
it has a token. The other two run without it. Make a fine-grained token on
GitHub that can only read this repository. `DRY_RUN` is on, so the program
prints what it would file. Then store it, and paste the token when the command
waits:

```sh
eval "$(localstack env)"
read -rs TOKEN && printf %s "$TOKEN" \
  | vault kv put -mount=secret default/cluster-maintainer/github token=-
```

You should see the secret's version number.

### Step 3: Run the playbook

```sh
just --justfile bootstrap/justfile --working-directory bootstrap cluster_maintainer
```

It builds the images, attacks their sandbox on the board, copies the credentials
and starts the programs. This takes about five minutes. You should see
`failed=0`. When an attack gets through, it stops before it copies a credential.

### Step 4: Ask a question

Follow [How to ask the cluster maintainer](ask-the-cluster-maintainer.md). An
answer shows that the gateway, the board, the logs and the model all work.

## Additional resources

- [The board](../../.okf/nodes/orange-pi-rv2.md): what runs there, and where to
  look when something is wrong.
- [ADR
  0072](../../.okf/decisions/0072-the-cluster-maintainer-runs-on-a-risc-v-board-outside-nomad.md):
  why it runs outside Nomad.
