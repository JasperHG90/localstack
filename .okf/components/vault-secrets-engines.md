---
type: component
title: Vault's dynamic secrets engines
description: "The four engines that mint short-lived credentials: nomad and consul, whose mounts and management tokens Ansible owns while Terraform owns the roles, and the redis and postgres database engines, which Terraform owns end to end, postgres from the applications root. Says who reads each role and records the traps: lease TTL is a mount property, Redis users vanish on restart, and a max_ttl too short restarts the consumer."
tags: [vault, secrets-engines, nomad, consul, redis, postgres, database, terraform, ansible]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: machine-roles-tf
    resource: deployments/infrastructure/machine_roles.tf
  - id: database-tf
    resource: deployments/infrastructure/database.tf
  - id: applications-database-tf
    resource: deployments/applications/database.tf
  - id: nomad-server-tasks
    resource: bootstrap/roles/nomad_server/tasks/main.yml
  - id: enable-consul-secrets
    resource: bootstrap/playbooks/enable_consul_secrets.yml
  - id: broker-py
    resource: cli/src/localstack_cli/auth/broker.py
  - id: infrastructure-services-tf
    resource: deployments/infrastructure/services.tf
---

# Vault's dynamic secrets engines

Four Vault engines mint short-lived credentials on this cluster: `nomad/`,
`consul/`, `redis/` and `postgres/`. Besides these, jobs read static KV values and the
identity tokens described in
[the workload identity chain](/components/workload-identity-chain.md).
Postgres credentials come from KV for every job. The `postgres/` engine has had
no consumer since Bifrost was removed
([ADR 0005](/decisions/0005-postgres-credentials-come-from-vaults-database-engine.md)).

## Who owns what

| Engine | Mount and config | Roles | Upstream policy |
|---|---|---|---|
| `nomad/` | Ansible, `bootstrap/roles/nomad_server/tasks/main.yml` (`secrets enable`, `config/access` with the Nomad bootstrap token, `config/lease ttl=30m max_ttl=1h`) | Terraform, `machine_roles.tf` | Terraform (`nomad_acl_policy`, through `nomad.manage`) |
| `consul/` | Ansible, `bootstrap/playbooks/enable_consul_secrets.yml` (`secrets enable`, `config/access` with the Consul management token) | Terraform, `machine_roles.tf` | Ansible (`community.general.consul_policy`) |
| `redis/` | Terraform, `database.tf` | Terraform, `database.tf` | none, Redis ACL rules are inline |
| `postgres/` | Terraform, the applications root's `database.tf` ([ADR 0060](/decisions/0060-the-postgres-database-engine-lives-in-the-applications-root.md)) | the same file, and each job's policy and JWT role in infrastructure `machine_roles.tf` | none, the creation statements grant the job's owner role |

The split follows one rule: the bootstrap management token Vault holds for
Nomad or Consul never reaches Terraform. Ansible reads each on the manager
and writes it into `config/access`, and Vault never returns it. F5 set this
up for Nomad and F6 copied it for Consul.

That rule does not keep management rights out of Terraform. Every
infrastructure plan and apply reads `data.vault_nomad_access_token.manage`,
a fresh Nomad management token minted from `nomad/creds/manage`, and feeds
it to `provider "nomad" { alias = "manage" }` in `machine_roles.tf`. The
token is short-lived (30m lease) and lands in Terraform state, but it is a
full management token. Consul has no such role, so no Consul management
token reaches Terraform.

The two sides are not symmetric. Nomad ACL policies are Terraform's, written
through the aliased `nomad.manage` provider. The Consul `deploy` policy is
Ansible's, because provider 5.3.0 attaches a Consul policy to a role only by
name and cannot write its rules, so authoring it in Terraform would need the
management token. F6's plan had asked for both, Terraform owning the policy
and never holding the token. The provider schema made that impossible, and
the operator chose Ansible. F13's plan records that F11's first review
failed on assuming the two were symmetric.

## Roles and who reads them

| Path | Mints | Read by |
|---|---|---|
| `nomad/creds/deploy` | client token, `deploy` policy | `localstack login` for the operator, which becomes `NOMAD_TOKEN` for both roots |
| `nomad/creds/manage` | management token | `localstack login` for status commands, and `data.vault_nomad_access_token.manage` on every infrastructure plan |
| `nomad/creds/dash_read` | client token, `dash-read` policy | the dash job, through its `dash` JWT role |
| `consul/creds/deploy` | token, Ansible's `deploy` policy (TTL 30m, max 60m) | `localstack login`, exported by `localstack env` for the state backend and the applications root's provider |
| `redis/creds/cache-<job>` | a Redis ACL user limited to `~<job>:*` | the job named in `local.redis_cache_consumers`, `embark` today |
| `postgres/creds/<job>` | a Postgres user `IN ROLE` the job's owner role, which it `SET ROLE`s to on login (1h renewal, 720h max) | the job named in `local.postgres_dynamic_consumers`, `agentgateway` today, through JWT role `postgres-<job>` |

The operator reaches `nomad/creds/deploy`, `nomad/creds/manage` and
`consul/creds/deploy` through exact grants in the `developer` policy
(`identity.tf`). The field names differ per engine
(`secret_id` for Nomad, `token` for Consul), and `cli/src/localstack_cli/auth/broker.py`
is the one place that maps them. How Terraform consumes these is
[Terraform deployer credentials](/components/deployer-credentials.md). How a
job gets permission to read one is
[the workload identity chain](/components/workload-identity-chain.md).

## Traps in the Nomad and Consul engines

- **Lease TTL is a mount property for Nomad.** `vault_nomad_secret_role` takes
  no `ttl`, so the 30m/1h lease is set in Ansible. F5's plan assumed the
  role took one. The Consul role does take `ttl` and `max_ttl`.
- **`type` on a Nomad role is a writable field, not a ceiling.** G2 found
  that a second role with `type = "management"` mints what the ACL resources
  need, which removed a planned move to Ansible. It also means anyone who can
  write `nomad/role/*` can turn `deploy` into a management role. F13's plan
  review traced that route from `nomad/role/*` to the Vault root token.
- **Dynamic host volumes need namespace capabilities.** `host_volume "*"`
  governs mounting. Creating a volume needs `host-volume-*` in the namespace.
  F5's ticket had these confused, and a live review caught it.
- **Consul `session_prefix`.** State locking creates sessions. F6's first
  `session_prefix "terraform/"` granted nothing, because session rules match
  node names. The Ansible policy now uses `session_prefix ""`.
- **Management tokens pile up.** Every infrastructure plan mints a fresh
  `vault-manage-*` token and Terraform never revokes a data source's lease,
  so they live until they age out within the hour.

## The redis database engine

`database.tf` owns the mount, the connection and one role per consumer.
`machine_roles.tf` owns the matching policy and JWT role, keyed off the same
`local.redis_cache_consumers`. Adding a job there creates all three. One role
per job, not a shared `cache` role, is
[ADR 0006](/decisions/0006-each-converted-job-gets-its-own-vault-jwt-role.md)
applied to Redis.

Order matters inside one apply:

- `vault_mount.redis` `depends_on` `vault_policy.developer`, because the
  operator's token needs the exact `sys/mounts/redis` grant first.
- The connection `depends_on` `nomad_job.redis` (which sets `detach = false`)
  and `null_resource.firewall`, because `verify_connection` dials Redis during
  apply.

Traps:

- **The mount is `redis`, not `database`.** S2's spike created a `database`
  mount from the applications root and kept it for later work. Its file was
  deleted in commit 19c1696, and that root's state may still track the mount,
  so reusing the path risks one root destroying the other's engine.
- **Redis users exist only in memory.** Any restart of the redis task wipes
  every minted user while Vault still holds valid leases. A renewal does not
  re-create them, because `renew_statements` is empty. The fix is restarting
  the consumer (`nomad job restart embark`) so it mints again. Until then
  embark serves uncached.
- **`max_ttl` decides restarts.** At `max_ttl` the template must mint a new
  user, the password changes, and embark's `change_mode = "restart"` fires.
  At 1h that was 17 restarts in 15 hours of a GPU service with a 25-second
  model load. It is 720h now, and the cost is the slow recovery above.
- **`+@connection` is required.** Without it clients fail on `PING`,
  `SELECT` and the connect handshake.
- **The firewall rule names the consumer's node, and ufw ignores it.**
  `deployments/infrastructure/services.tf` allows 6379 from the embark node
  and from firebat, where Vault runs. Podman publishes the port through DNAT,
  which skips ufw, so any LAN host can open a connection and the ACL users
  are the real gate, as [the Redis cache](/components/redis.md) explains.
  Add a new consumer's node to the entry anyway, so the rule is right if the
  job ever moves to host networking.

## The postgres database engine

Built on 2026-12-12 for Bifrost, from the S2 findings in the [Postgres dynamic
credentials proposal](/proposals/postgres-dynamic-credentials.md). The mount,
the connection, the `vault-dbengine-admin` role and one Vault role per job are
in the applications root, because only it has the `postgresql` provider and
the write-only chain must write the admin role and the connection in one
apply. Each job's policy and JWT role stay in infrastructure, with a second
`local.postgres_dynamic_consumers` a test keeps equal to the first. The
`developer` grants on `sys/mounts/postgres`, `postgres/config/*` and
`postgres/roles/*` are infrastructure's, so it applies first.

Traps:

- **Never update `vault-dbengine-admin` in place while a lease is live.**
  `cyrilgdn/postgresql` revokes every membership on any role update, which
  strips the admin's hold on live users and its admin option on the owner
  roles. Rotate with `vault write -f postgres/rotate-root/postgres`. The
  [write-only credentials practice](/practices/terraform-write-only-credentials.md)
  has the history.
- **A revoke does not end open sessions.** Dropping the role refuses new
  logins, and a pool's held connections keep working until the job restarts.
- **The mount is `postgres`, not `database`,** for the same reason the Redis
  engine avoided it.

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- loop ticket `F5-foundation-vault-nomad-secrets-engine` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `F6-foundation-vault-consul-secrets-engine` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `S2-spike-postgres-vault-creds` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `G2-nomad-ui-oidc-login` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `R3-rollout-postgres-vault-db-creds`: stage `blocked` in `.loop/ledger.json` as of commit `48f52e2`, since deleted
