### Secret KV2 mount
resource "vault_mount" "kvv2" {
  path        = var.secret_mount
  type        = "kv"
  options     = { version = "2" }
  description = "KV Version 2 secret engine mount"
}

### SeaweedFS admin credentials
resource "random_password" "seaweedfs_admin_secret_key" {
  length  = 40
  special = false
}

resource "vault_kv_secret_v2" "seaweedfs_admin" {
  mount = vault_mount.kvv2.path
  name  = "default/seaweedfs/admin"
  data_json = jsonencode({
    access_key = "admin"
    secret_key = random_password.seaweedfs_admin_secret_key.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Signs the session tokens SeaweedFS's STS hands out for workload
### identities. Rendered into its IAM config by the job, base64 as SeaweedFS
### expects.
resource "random_password" "seaweedfs_sts_signing_key" {
  length  = 32
  special = false
}

resource "vault_kv_secret_v2" "seaweedfs_sts" {
  mount = vault_mount.kvv2.path
  name  = "default/seaweedfs/sts"
  data_json = jsonencode({
    signing_key = base64encode(random_password.seaweedfs_sts_signing_key.result)
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### The bearer token the filer webhook sends to the ov-sync receiver. Both
### tasks that read it are in the seaweedfs job, so it sits under that job's
### path alone.
resource "random_password" "seaweedfs_webhook_token" {
  length  = 48
  special = false
}

resource "vault_kv_secret_v2" "seaweedfs_webhook" {
  mount = vault_mount.kvv2.path
  name  = "default/seaweedfs/webhook"
  data_json = jsonencode({
    token = random_password.seaweedfs_webhook_token.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Grafana admin password
resource "random_password" "grafana_admin" {
  length  = 24
  special = false
}

resource "vault_kv_secret_v2" "grafana_admin_credentials" {
  mount = vault_mount.kvv2.path
  name  = "default/grafana/admin"
  data_json = jsonencode({
    username = "admin"
    password = random_password.grafana_admin.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Grafana's OIDC client credentials. No `random_password` here, unlike the
### admin password above: Vault mints the secret when it creates the client,
### so this resource only publishes what already exists.
###
### `detect-private-key` will NOT catch one of these if it leaks into a tracked
### file — it matches a fixed list of PEM headers, and `hvo_secret_...` is not
### one (docs/how-to/add-a-vault-oidc-client.md, step 8). The hook staying green is not
### evidence the secret stayed out of the repo.
resource "vault_kv_secret_v2" "grafana_oidc_client" {
  mount = vault_mount.kvv2.path
  name  = "default/grafana/oidc"
  data_json = jsonencode({
    client_id     = vault_identity_oidc_client.grafana.client_id
    client_secret = vault_identity_oidc_client.grafana.client_secret
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Postgres root password
resource "random_password" "postgres_root" {
  length  = 16
  special = false
}

resource "vault_kv_secret_v2" "postgres_root_credentials" {
  mount = vault_mount.kvv2.path
  name  = "default/postgres/localstack"
  data_json = jsonencode({
    username = "localstack"
    password = random_password.postgres_root.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Redis admin password: the `default` user's password, which Vault's
### redis-database-plugin authenticates with to mint and revoke every
### caller's short-lived ACL user (database.tf). No caller ever
### reads this secret directly.
resource "random_password" "redis_admin" {
  length  = 24
  special = false
}

resource "vault_kv_secret_v2" "redis_admin_credentials" {
  mount = vault_mount.kvv2.path
  name  = "default/redis/admin"
  data_json = jsonencode({
    username = "default"
    password = random_password.redis_admin.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Bifrost admin creds — synced copy for Prometheus /metrics basic_auth.
### The bifrost admin creds live at default/bifrost/credentials (externally
### seeded). Prometheus's nomad-workloads role grants read on default/prometheus/*
### only, so rather than widen that policy we copy the creds into Prometheus's
### own prefix here. Drift risk: rotating default/bifrost/credentials without a
### terraform apply leaves Prometheus scraping with stale creds (401).
### A data source (not an ephemeral read) is required: the synced creds persist
### in state via data_json, and ephemeral values cannot flow into a
### non-write-only attribute.
data "vault_kv_secret_v2" "bifrost_admin" {
  mount = var.secret_mount
  name  = "default/bifrost/credentials"
}

resource "vault_kv_secret_v2" "prometheus_bifrost_admin" {
  mount = vault_mount.kvv2.path
  name  = "default/prometheus/bifrost-admin"
  data_json = jsonencode({
    username = data.vault_kv_secret_v2.bifrost_admin.data.username
    password = data.vault_kv_secret_v2.bifrost_admin.data.password
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Each OpenViking consumer's userpass password. Same shape as the operator's
### below, one entry per person, and the only way that person learns it.
resource "vault_kv_secret_v2" "openviking_consumer_credentials" {
  for_each = var.vault_openviking_consumers

  mount = vault_mount.kvv2.path
  name  = "default/vault/${each.key}"
  data_json = jsonencode({
    username = each.key
    password = random_password.openviking_consumer[each.key].result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Human operator's userpass password. Generated, never in the repo or tfvars.
resource "vault_kv_secret_v2" "vault_operator_credentials" {
  mount = vault_mount.kvv2.path
  name  = "default/vault/operator"
  data_json = jsonencode({
    username = var.vault_operator_username
    password = random_password.operator.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Smoke-test OIDC client credentials. client_secret is provider-generated;
### it must reach KV2 and never a .tf literal. Note detect-private-key does
### NOT guard this: that hook matches PEM headers only.
resource "vault_kv_secret_v2" "oidc_smoke_client" {
  mount = vault_mount.kvv2.path
  name  = "default/vault/oidc-smoke"
  data_json = jsonencode({
    client_id     = vault_identity_oidc_client.smoke.client_id
    client_secret = vault_identity_oidc_client.smoke.client_secret
    issuer        = "https://${var.vault_issuer_host}/v1/identity/oidc/provider/${vault_identity_oidc_provider.lab.name}"
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### oauth2-proxy OIDC client credentials, under the service's own prefix.
### Same shape as oidc_smoke_client above: client_secret is provider-generated
### and must reach KV2, never a .tf literal. detect-private-key does NOT catch
### this — it matches PEM headers, not `hvo_secret_...`.
resource "vault_kv_secret_v2" "oauth2_proxy_oidc_client" {
  mount = vault_mount.kvv2.path
  name  = "default/oauth2-proxy/oidc"
  data_json = jsonencode({
    client_id     = vault_identity_oidc_client.oauth2_proxy.client_id
    client_secret = vault_identity_oidc_client.oauth2_proxy.client_secret
    issuer        = "https://${var.vault_issuer_host}/v1/identity/oidc/provider/${vault_identity_oidc_provider.lab.name}"
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### ov-dash OIDC client credentials, under the job's own prefix because that is
### the only place the shared `nomad-workloads` policy grants it a read
### (secret/data/<ns>/<job_id>/*). ov-dash templates both halves from here, so
### neither reaches the jobspec Nomad stores and `nomad job inspect` prints —
### the applications root could read them by static name instead, with
### `vault_identity_oidc_client_creds`, but that interpolates the secret into
### the jobspec.
###
### Same shape as the two above: Vault mints the secret when it creates the
### client, so this publishes what already exists. detect-private-key does NOT
### guard it — that hook matches PEM headers, not `hvo_secret_...`.
resource "vault_kv_secret_v2" "ov_dash_oidc_client" {
  mount = vault_mount.kvv2.path
  name  = "default/ov-dash/oidc"
  data_json = jsonencode({
    client_id     = vault_identity_oidc_client.ov_dash.client_id
    client_secret = vault_identity_oidc_client.ov_dash.client_secret
    issuer        = "https://${var.vault_issuer_host}/v1/identity/oidc/provider/${vault_identity_oidc_provider.lab.name}"
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### oauth2-proxy cookie secret. 32 raw ASCII characters, passed straight
### through with no base64 wrapping: oauth2-proxy's SecretBytes
### base64url-decodes the value before measuring it, so 32 alphanumerics
### arrive as 24 bytes — one of its three legal sizes (16/24/32).
resource "random_password" "oauth2_proxy_cookie_secret" {
  length  = 32
  special = false
}

resource "vault_kv_secret_v2" "oauth2_proxy_cookie_secret" {
  mount = vault_mount.kvv2.path
  name  = "default/oauth2-proxy/cookie"
  data_json = jsonencode({
    secret = random_password.oauth2_proxy_cookie_secret.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### The same two secrets again, under oauth2-proxy-registry-ui's OWN prefix.
### Not duplication for its own sake: both proxies declare a bare `vault {}`,
### so the nomad-workloads role scopes each to
### secret/data/default/<job_id>/*. Job `oauth2-proxy-registry-ui` reading
### `default/oauth2-proxy/*` gets a 403, its templates never render, and the
### task never registers — which is exactly how it failed the first time.
### Same copy-under-the-consumer shape embark and registry-ui already use.
###
### The values are shared deliberately: one OIDC client carrying every
### proxy's redirect URI, and one cookie secret. The proxies gate different
### hostnames, so their cookies never collide.
resource "vault_kv_secret_v2" "oauth2_proxy_registry_ui_oidc_client" {
  mount = vault_mount.kvv2.path
  name  = "default/oauth2-proxy-registry-ui/oidc"
  data_json = jsonencode({
    client_id     = vault_identity_oidc_client.oauth2_proxy.client_id
    client_secret = vault_identity_oidc_client.oauth2_proxy.client_secret
    issuer        = "https://${var.vault_issuer_host}/v1/identity/oidc/provider/${vault_identity_oidc_provider.lab.name}"
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

resource "vault_kv_secret_v2" "oauth2_proxy_registry_ui_cookie_secret" {
  mount = vault_mount.kvv2.path
  name  = "default/oauth2-proxy-registry-ui/cookie"
  data_json = jsonencode({
    secret = random_password.oauth2_proxy_cookie_secret.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### And again under oauth2-proxy-openobserve's own prefix, for the same reason.
resource "vault_kv_secret_v2" "oauth2_proxy_openobserve_oidc_client" {
  mount = vault_mount.kvv2.path
  name  = "default/oauth2-proxy-openobserve/oidc"
  data_json = jsonencode({
    client_id     = vault_identity_oidc_client.oauth2_proxy.client_id
    client_secret = vault_identity_oidc_client.oauth2_proxy.client_secret
    issuer        = "https://${var.vault_issuer_host}/v1/identity/oidc/provider/${vault_identity_oidc_provider.lab.name}"
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

resource "vault_kv_secret_v2" "oauth2_proxy_openobserve_cookie_secret" {
  mount = vault_mount.kvv2.path
  name  = "default/oauth2-proxy-openobserve/cookie"
  data_json = jsonencode({
    secret = random_password.oauth2_proxy_cookie_secret.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### Alloy's OpenObserve ingestion token. This root writes the path so Alloy's
### template has something to render. The applications root mints the real
### token and patches it in (terraform_data.openobserve_alloy_token), so this
### resource ignores the value after the first write, and never reads it back
### (disable_read), so the real token stays out of this root's state. The
### placeholder must stay non-empty: OpenObserve answers it with 401 and only
### the OpenObserve leg drops its batches, where a config Alloy refuses would
### stop log shipping on every node.
resource "vault_kv_secret_v2" "alloy_openobserve" {
  mount = vault_mount.kvv2.path
  name  = "default/alloy/openobserve"
  data_json = jsonencode({
    token = "unset"
  })
  disable_read        = true
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }

  lifecycle {
    ignore_changes = [data_json]
  }
}

### The host metrics collector's copy of Alloy's ingestion token. Nomad's
### Vault policy lets a job read only its own KV prefix, so it cannot read
### default/alloy/openobserve. Same shape and reasons as alloy_openobserve
### above: the applications root patches the token in
### (terraform_data.openobserve_otel_hostmetrics_token).
resource "vault_kv_secret_v2" "otel_hostmetrics_openobserve" {
  mount = vault_mount.kvv2.path
  name  = "default/otel-hostmetrics/openobserve"
  data_json = jsonencode({
    token = "unset"
  })
  disable_read        = true
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }

  lifecycle {
    ignore_changes = [data_json]
  }
}

### Prometheus's OpenObserve ingestion token for remote_write. Same shape and
### reasons as alloy_openobserve above: the applications root mints the token
### (terraform_data.openobserve_prometheus_token), and until it does,
### OpenObserve answers the placeholder with 401 and Prometheus drops those
### batches while scraping goes on.
resource "vault_kv_secret_v2" "prometheus_openobserve" {
  mount = vault_mount.kvv2.path
  name  = "default/prometheus/openobserve"
  data_json = jsonencode({
    token = "unset"
  })
  disable_read        = true
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }

  lifecycle {
    ignore_changes = [data_json]
  }
}

### --- backup job credentials -----------------------------------------------

resource "vault_kv_secret_v2" "backup_postgres_db_credentials" {
  mount = vault_mount.kvv2.path
  name  = "default/backup-postgres/postgres"
  data_json = jsonencode({
    username = "localstack"
    password = random_password.postgres_root.result
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

resource "vault_kv_secret_v2" "backup_postgres_gcs_credentials" {
  mount = vault_mount.kvv2.path
  name  = "default/backup-postgres/gcs"
  data_json = jsonencode({
    service_account_json = base64decode(google_service_account_key.backup.private_key)
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

### restore-s3 reads only `default/restore-s3/*` (a dispatched job keeps its
### parent's id), so it gets its own copy of the backup key.
resource "vault_kv_secret_v2" "restore_s3_gcs_credentials" {
  mount = vault_mount.kvv2.path
  name  = "default/restore-s3/gcs"
  data_json = jsonencode({
    service_account_json = base64decode(google_service_account_key.backup.private_key)
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}

resource "vault_kv_secret_v2" "backup_s3_gcs_credentials" {
  mount = vault_mount.kvv2.path
  name  = "default/backup-s3/gcs"
  data_json = jsonencode({
    service_account_json = base64decode(google_service_account_key.backup.private_key)
  })
  delete_all_versions = false
  custom_metadata {
    max_versions = 5
    data = {
      managed_by = "terraform"
    }
  }
}
