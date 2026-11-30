locals {
  roles = [
    "ducklake_owner",
    "ducklake_reader",
    "phoenix",
    "bifrost",
    "openviking",
    "mlflow"
  ]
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
    mlflow = {
      owner      = "mlflow"
      readers    = []
      extensions = []
    }
    # mlflow-oidc-auth's users, permissions, access tokens and sessions. Its
    # own database, not a schema in `mlflow`: both run Alembic and would
    # fight over one alembic_version table.
    mlflow_auth = {
      owner      = "mlflow"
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

resource "random_password" "password" {
  for_each = toset(local.roles)
  length   = 16
  special  = false
}

resource "postgresql_role" "role" {
  for_each = toset(local.roles)
  name     = each.key
  login    = true
  password = random_password.password[each.key].result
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
