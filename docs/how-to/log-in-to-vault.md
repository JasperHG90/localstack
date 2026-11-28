---
description: Log in to Vault as yourself with userpass and a TOTP passcode, so your token carries the identity that group membership and OIDC assignments need.
stale_after: 2027-01-19
sources:
  - resource: deployments/infrastructure/identity.tf
  - resource: deployments/infrastructure/secrets.tf
---

# How to log in to Vault

## Introduction

Log in to Vault as yourself, with the `userpass` backend, so your token
carries an identity. Do this before any task gated on identity: group
membership, and therefore OIDC assignment, resolves through the entity.

Every login on the `userpass` mount asks for a TOTP passcode after the
password. [How to roll out Vault login MFA](roll-out-vault-login-mfa.md) has
the enrollment recipes.

## Prerequisites

- The `localstack` CLI
  ([How to install the localstack CLI](install-the-localstack-cli.md)) and a
  network route to `vault.lab.orangecluster.nl`.
- The operator password. Terraform generates it into
  `secret/default/vault/operator`, so the first read needs a token from
  someone already logged in, or the bootstrap root token
  ([How to get the operator password](get-the-operator-password.md)).
- An authenticator enrolled with `just mfa_enroll <username>`. An account
  with no enrolled authenticator cannot complete the login.

## Directions

### Step 1: Log in

```
localstack login --vault-addr https://vault.lab.orangecluster.nl
```

It asks for the password, then for the passcode your authenticator shows.
The username defaults to `$LOCALSTACK_VAULT_USERNAME`, then `operator`, and
`-u` overrides it. The same run brokers your Nomad and Consul tokens, so a
missing grant fails here instead of in a later `terraform apply`. Without the
CLI, `vault login -method=userpass username=operator` gives a Vault token
alone.

### Step 2: Load the session into your shell

```
eval "$(localstack env)"
```

This exports `VAULT_TOKEN`, `NOMAD_TOKEN`, `CONSUL_HTTP_TOKEN` and
`CONSUL_TOKEN`. Set `VAULT_ADDR` yourself for the `vault` CLI. Every `just`
recipe that runs Terraform does this for you.

### Step 3: Confirm the login produced an identity

Confirm the login produced an identity, not just a token:

```
vault token lookup -format=json | jq -r '.data.entity_id'
```

A non-empty `entity_id` is the point of the whole userpass backend. Group
membership, and therefore OIDC assignment, resolves through the entity. The
root token from bootstrap has an empty `entity_id`, so it cannot exercise
anything gated on identity, which is why it is not a substitute for logging
in.

## Additional resources

- [Human login to Vault](../reference/vault-human-auth.md): what the login
  grants, and the issuer it feeds.
- [How to rotate the Vault operator password](rotate-the-vault-operator-password.md)
