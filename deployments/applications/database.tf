locals {
  roles = [
    "ducklake_owner",
    "ducklake_reader",
    "phoenix",
    "bifrost",
    "openviking",
    "openfga",
    "otel_postgres",
    "dex"
  ]
  ### postgresql_role sets a role's memberships to exactly what roles names,
  ### so a membership granted by postgresql_grant_role must be named here too.
  role_memberships = {
    otel_postgres = ["pg_monitor"]
  }
  databases = {
    ducklake = {
      owner      = "ducklake_owner"
      readers    = ["ducklake_reader"]
      extensions = []
    }
    phoenix = {
      owner      = "phoenix"
      readers    = []
      extensions = []
    }
    # Bifrost config_store: persists governance virtual keys across restarts so
    # the admin UI can manage them. An empty DB is enough; Bifrost migrates its
    # own schema on startup.
    bifrost = {
      owner      = "bifrost"
      readers    = []
      extensions = []
    }
    openviking = {
      owner      = "openviking"
      readers    = []
      extensions = ["vector"]
    }
    # OpenObserve's role bindings. The prestart task in openfga.hcl runs
    # `openfga migrate`, so an empty DB is enough.
    openfga = {
      owner      = "openfga"
      readers    = []
      extensions = []
    }
    # Dex's signing keys, sessions and refresh tokens (services/dex.hcl). Dex
    # creates its own tables on start.
    dex = {
      owner      = "dex"
      readers    = []
      extensions = []
    }
  }

  database_reader_map = {
    for tuple in flatten([
      for db_name, db_info in local.databases : [
        for reader in db_info.readers : {
          key = "${db_name}__${reader}"
          value = {
            database = db_name
            role     = reader
          }
        }
      ]
    ]) : tuple.key => tuple.value
  }
}

### An owner role in local.postgres_dynamic_owners gets no password and cannot
### log in: its job logs in as a user Vault mints, which runs SET ROLE to it.
resource "random_password" "password" {
  for_each = setsubtract(toset(local.roles), local.postgres_dynamic_owners)
  length   = 16
  special  = false
}

resource "postgresql_role" "role" {
  for_each = toset(local.roles)
  name     = each.key
  login    = !contains(local.postgres_dynamic_owners, each.key)
  password = contains(local.postgres_dynamic_owners, each.key) ? null : random_password.password[each.key].result
  roles    = lookup(local.role_memberships, each.key, [])
}

resource "postgresql_database" "database" {
  for_each               = local.databases
  name                   = each.key
  owner                  = postgresql_role.role[each.value.owner].name
  lc_collate             = "C"
  connection_limit       = -1
  allow_connections      = true
  alter_object_ownership = true
}

resource "postgresql_extension" "extension" {
  for_each = {
    for tuple in flatten([
      for db_name, db_info in local.databases : [
        for ext in db_info.extensions : {
          key      = "${db_name}__${ext}"
          database = db_name
          name     = ext
        }
      ]
    ]) : tuple.key => tuple
  }

  name     = each.value.name
  database = postgresql_database.database[each.value.database].name
}

// See: https://ducklake.select/docs/stable/duckdb/guides/access_control
resource "postgresql_grant" "reader" {
  for_each = local.database_reader_map

  database    = postgresql_database.database[each.value.database].name
  role        = postgresql_role.role[each.value.role].name
  schema      = "public"
  object_type = "table"
  privileges  = ["SELECT"]
}

### The OpenTelemetry Collector's login (services/otel-postgres.hcl). pg_monitor
### reads pg_stat_activity and the statistics views and writes nothing.
resource "postgresql_grant_role" "otel_postgres_monitor" {
  role       = postgresql_role.role["otel_postgres"].name
  grant_role = "pg_monitor"
}

### --- Vault-minted Postgres users ------------------------------------------

### Jobs that log in to Postgres as a user Vault mints per lease, not with a
### static password (ADR 0005). Each entry names the job id and the role that
### owns its database. The owner role becomes NOLOGIN with no password, and
### each entry gets a `vault_database_secret_backend_role` below. The job's
### Vault policy and jwt-nomad role are in the infrastructure root's
### machine_roles.tf, whose own `local.postgres_dynamic_consumers` must name
### the same jobs (a test checks). The job then opts in with
### `vault { role = "postgres-<job>" }` and reads `postgres/creds/<job>`.
###
### The engine lives here, not in the infrastructure root, because only this
### root has the `postgresql` provider that creates its admin role, and the
### write-only chain below must write that role, its KV copy and the Vault
### connection in the same apply (draft ADR 0060).
locals {
  postgres_dynamic_consumers = {
    bifrost = { owner = "bifrost" }
  }
  postgres_dynamic_owners = toset([for c in local.postgres_dynamic_consumers : c.owner])

  ### One version for the whole write-only chain. An ephemeral value is made
  ### fresh on every run and stored nowhere, so the role, the connection and
  ### the KV copy agree only when all three write in the same apply. Do NOT
  ### bump it to rotate the password: see the admin role below.
  postgres_admin_password_version = "1"
}

ephemeral "random_password" "postgres_admin" {
  length  = 32
  special = false
}

### The identity Vault mints users AS, never the `localstack` root, which three
### other consumers share (postgres.md).
###
### NEVER CHANGE THIS ROLE IN PLACE WHILE A LEASE IS LIVE, and with a 720h
### max_ttl one always is. cyrilgdn/postgresql 1.26.0 runs `revokeRoles` then
### `grantRoles` on every update of a role, whatever attribute changed: it
### revokes every membership this role holds and grants back only `roles`,
### without ADMIN OPTION. That strips the admin option the grants below give
### on each owner, and the admin's own membership in every live minted user
### (PostgreSQL 16+ makes the creator a member WITH ADMIN OPTION), which is
### what lets Vault drop that user on revoke. Rotate the password with
### `vault write -f postgres/rotate-root/postgres` instead; only Vault then
### knows it, and the KV copy in secrets.tf is stale until deleted.
###
### `roles` is left unset and ignored for the same reason: the provider reads
### every live minted user into it, so naming owners here would show drift on
### every plan, and applying that drift is the update above. The owner
### memberships come from `postgresql_grant_role.vault_dbengine_admin`.
resource "postgresql_role" "vault_dbengine_admin" {
  name        = "vault-dbengine-admin"
  login       = true
  create_role = true

  password_wo         = ephemeral.random_password.postgres_admin.result
  password_wo_version = local.postgres_admin_password_version

  lifecycle {
    ignore_changes = [roles]
  }
}

### WITH ADMIN OPTION is load-bearing: from PostgreSQL 16 a CREATEROLE role
### may grant only memberships it holds ADMIN on, and every creation statement
### below grants an owner role to the user it mints. Without it `vault read`
### fails with `permission denied to grant role`, long after the apply passed.
resource "postgresql_grant_role" "vault_dbengine_admin" {
  for_each = local.postgres_dynamic_owners

  role              = postgresql_role.vault_dbengine_admin.name
  grant_role        = postgresql_role.role[each.value].name
  with_admin_option = true
}

### Mounted at `postgres`, not `database`: the S2 PoC used `database` from this
### root, and the Redis engine's comment in the infrastructure root's
### database.tf explains why neither engine reuses that name. The `developer`
### policy grants `sys/mounts/postgres`, so the infrastructure root applies
### first.
resource "vault_mount" "postgres" {
  path        = "postgres"
  type        = "database"
  description = "Postgres users minted per lease for local.postgres_dynamic_consumers"
}

### `connection_url` keeps its {{username}} and {{password}} templates: they
### are how Vault fills in the credential below. The `postgres` database is
### only where Vault logs in; minted users connect to their own database.
resource "vault_database_secret_backend_connection" "postgres" {
  backend       = vault_mount.postgres.path
  name          = "postgres"
  allowed_roles = keys(local.postgres_dynamic_consumers)

  postgresql {
    connection_url = "postgresql://{{username}}:{{password}}@${data.consul_service.postgres.service[0].node_address}:5432/postgres?sslmode=disable"
    username       = postgresql_role.vault_dbengine_admin.name

    password_wo         = ephemeral.random_password.postgres_admin.result
    password_wo_version = local.postgres_admin_password_version
  }

  depends_on = [postgresql_grant_role.vault_dbengine_admin]
}

### The SET ROLE statement is what makes revocation work. Without it a table
### the minted user creates is owned by that user, DROP ROLE then fails, and
### Vault still reports the lease revoked while the user keeps logging in
### (ADR 0005). With it every object lands on the owner, as it did under the
### static role. RESET ROLE and DISCARD ALL fall back to it too; only an
### explicit SET ROLE NONE does not (spike:postgres-dynamic-credentials/4).
###
### TTLs follow the Redis engine: a renewal keeps the same user and costs
### nothing, but a new user changes the rendered password and restarts the
### job, so max_ttl re-mints once a month instead of once an hour.
resource "vault_database_secret_backend_role" "postgres" {
  for_each = local.postgres_dynamic_consumers

  backend = vault_mount.postgres.path
  name    = each.key
  db_name = vault_database_secret_backend_connection.postgres.name

  creation_statements = [
    "CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}' IN ROLE \"${postgresql_role.role[each.value.owner].name}\";",
    "ALTER ROLE \"{{name}}\" SET ROLE \"${postgresql_role.role[each.value.owner].name}\";",
  ]

  default_ttl = 3600    # 1h renewal cadence
  max_ttl     = 2592000 # 720h, then a new user and one restart
}
