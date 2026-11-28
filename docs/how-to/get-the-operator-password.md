---
description: Read the Vault operator password out of band once, so localstack login can prompt for it.
stale_after: 2027-01-19
sources:
  - resource: deployments/infrastructure/secrets.tf
  - resource: deployments/infrastructure/identity.tf
---

# How to get the operator password

## Introduction

`localstack login` prompts for the `operator` password. You need it once, and
the CLI cannot fetch it for you.

## Prerequisites

- A Vault token that already works: the bootstrap root token, or a token
  from someone already logged in. A devcontainer `.env` that sets
  `VAULT_TOKEN` also works, though `.env.example` no longer ships one.
- A password manager to keep the password in.

## Directions

### Step 1: Read the password out of band

The `operator` password is in Vault at `secret/default/vault/operator`,
and reading it needs a Vault token, which is what login produces. So the CLI
cannot fetch the password it needs to log in. Get it out of band, once, with
a token that already works:

```sh
vault kv get -field=password secret/default/vault/operator
```

### Step 2: Store it in your password manager

Keep it in your password manager. `localstack login` prompts for it and never
stores it.

## Additional resources

- [`localstack login` reference](../reference/cli-login.md)
