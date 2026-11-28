---
description: "Install the released localstack CLI on any machine with uv, check its version, and log in to Vault."
stale_after: 2027-05-28
sources:
  - resource: cli/pyproject.toml
  - resource: cli/src/localstack_cli/main.py
  - resource: cli/src/localstack_cli/commands/login.py
  - resource: cli/src/localstack_cli/versions.py
---

# How to install the localstack CLI

## Introduction

Install `localstack` from a release tag, on a laptop or any machine without a
clone of this repository. You need it before `localstack login`, the
Terraform recipes or `localstack token s3`. The devcontainer installs its own
editable copy, so skip this page there.

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/) on your PATH.
  It fetches Python 3.12 for the tool if your machine lacks it.
- Network access to github.com, to fetch the tagged source.
- The operator password, for the last step. See
  [How to get the operator password](get-the-operator-password.md).

## Directions

### Step 1: Install the tagged release

```sh
uv tool install "git+https://github.com/JasperHG90/localstack@cli-v0.2.0#subdirectory=cli"
```

uv puts `localstack` in `~/.local/bin`. If the shell cannot find it, run
`uv tool update-shell` and open a new shell.

To move to a newer release later, run the same command with the new tag and
`--force`. Without `--force`, uv keeps the version already installed.

### Step 2: Check the version

```sh
localstack --version
```

You should see `0.2.0`, the version of the tag you installed.

### Step 3: Log in to Vault

```sh
localstack login --vault-addr https://vault.lab.orangecluster.nl
eval "$(localstack env)"
```

`login` asks for the password and then a TOTP passcode, and `localstack
whoami` should then print your entity and its policies.

`localstack deps` needs a checkout of this repository, because it reads the
pinned versions from `bootstrap/inventory/group_vars/all.yml`. The released
install cannot find that file from its own location, so outside a checkout
pass `--repo-root PATH` or set `LOCALSTACK_REPO_ROOT`.

## Additional resources

- [`localstack login`](../reference/cli-login.md): what the session holds
- [Pinned CLIs and PATH shims](../reference/cli-deps.md): `localstack deps`
- [Reading the cluster](../reference/cli-read-commands.md)
- The editable install the devcontainer uses: `just install_cli` in the root
  `justfile`
