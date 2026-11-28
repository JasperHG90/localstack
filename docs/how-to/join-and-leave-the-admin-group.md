---
description: Join the Vault admin group for an incident and leave it afterward, without wiping the group's other members.
stale_after: 2027-01-19
sources:
  - resource: deployments/infrastructure/identity.tf
---

# How to join and leave the admin group

## Introduction

Join the Vault `admin` group for an incident, when `developer` refuses
legitimate work, and leave it afterward. `admin` membership is outside
Terraform, so nothing reminds you to leave.
[Cluster roles](../reference/cluster-roles.md#admin-membership-is-not-managed-by-terraform)
says why.

## Prerequisites

- A `localstack login` session as yourself, not the root token
  ([How to log in to Vault](log-in-to-vault.md)). The recipes run
  `eval "$(localstack env)"` themselves.
- A checkout of this repository. The recipes are in its root `justfile`.

## Directions

### Step 1: Check who is in the group now

From the repository root:

```sh
just admin_status
```

It prints the members, your entity id, and `in admin: True` or `False`. An
empty `you` line means your token has no entity: the root token has none, so
log in as yourself first.

### Step 2: Join

```sh
just admin_join
```

It reads the current members and writes them back with your id added. Vault
replaces the whole membership list on every write, which is why the recipe
reads first. Write the list by hand only if the recipe is unavailable, and
then name every member who should stay: `member_entity_ids=""` empties the
group. The grant is live at once, with no new login. `localstack whoami` still
shows the policies cached at login, so it looks stale.

### Step 3: Leave when the incident is over

```sh
just admin_leave
```

It writes back every member except you and prints who remains. Run
`just admin_status` to confirm `in admin: False`.

## Additional resources

- [Cluster roles](../reference/cluster-roles.md)
- [How to revoke a lost or stolen session](revoke-a-lost-or-stolen-session.md)
