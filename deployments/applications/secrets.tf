resource "vault_kv_secret_v2" "postgres_credentials" {
  for_each = random_password.password
  mount    = var.secret_mount
  name     = "default/postgres/${each.key}"
  data_json = jsonencode({
    username = each.key
    password = random_password.password[each.key].result
  })
}

### The Postgres engine admin's password, for people (database.tf). Written
### write-only in the same apply as the role and the Vault connection, from the
### same ephemeral value. disable_read keeps the provider from reading it back
### into the computed `data` attribute, which would put it in state.
resource "vault_kv_secret_v2" "postgres_admin" {
  mount        = var.secret_mount
  name         = "default/postgres/vault-dbengine-admin"
  disable_read = true

  data_json_wo = jsonencode({
    username = postgresql_role.vault_dbengine_admin.name
    password = ephemeral.random_password.postgres_admin.result
  })
  data_json_wo_version = local.postgres_admin_password_version
}

### embark
###
### embark ships auth ON and refuses to start when it is enabled with no keys,
### so this is a precondition for the job, not a hardening step. One `read`
### key for cluster callers; embark also supports JWT via JWKS, which would let
### it verify Nomad workload identities, but that is a bigger change than
### standing the service up.
resource "random_id" "embark_api_key" {
  byte_length = 32
}

resource "vault_kv_secret_v2" "embark_auth" {
  mount = var.secret_mount
  name  = "default/embark/auth"
  data_json = jsonencode({
    api_key = random_id.embark_api_key.b64_url
  })
}

### The registry credential embark's model-pull task reads, copied under
### embark's OWN KV prefix rather than read from default/registry/auth.
###
### The nomad-workloads role grants a job read on
### `secret/data/<namespace>/<job_id>/*` and nothing else
### (bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2), so
### job `embark` reading the registry's own path gets a 403 and the prestart
### task never renders. Same reason the other
### copies here are under their consumer's prefix.
###
### Same values as vault_kv_secret_v2.registry_auth, minus the htpasswd hash:
### a puller needs the plaintext password, never the server's hash.
resource "vault_kv_secret_v2" "embark_registry_credentials" {
  mount = var.secret_mount
  name  = "default/embark/registry"
  data_json = jsonencode({
    username = "push"
    password = random_password.registry_push.result
  })
}

### registry-ui's OWN copy of the same registry credential, for the same
### reason embark needs one: the nomad-workloads role grants a job read only
### under secret/data/default/<job_id>/*, so job `registry-ui` reading
### default/registry/auth would 403. Read-only use — it lists repositories
### and reads manifests and small blobs; it never pushes.
resource "vault_kv_secret_v2" "registry_ui_credentials" {
  mount = var.secret_mount
  name  = "default/registry-ui/registry"
  data_json = jsonencode({
    username = "push"
    password = random_password.registry_push.result
  })
}

### embark's API key, copied beside the other provider keys so agentgateway can
### call embark. embark ships auth on, and a job reads only its own prefix, so
### reading default/embark/auth would 403.
resource "vault_kv_secret_v2" "agentgateway_embark_key" {
  mount = var.secret_mount
  name  = "default/agentgateway/providers/embark"
  data_json = jsonencode({
    API_KEY = random_id.embark_api_key.b64_url
  })
}

### OrangeClusterAlertBot's token, copied under the openobserve-watcher job's
### own prefix for the same reason as the copies above. Write-only, so the
### token never enters state, and the operator still edits one place:
### default/alerting/telegram. Terraform cannot see a change behind an
### ephemeral read, so bump data_json_wo_version after rotating the token.
ephemeral "vault_kv_secret_v2" "alert_bot_telegram" {
  mount = var.secret_mount
  name  = "default/alerting/telegram"
}

resource "vault_kv_secret_v2" "openobserve_watcher_telegram" {
  mount = var.secret_mount
  name  = "default/openobserve-watcher/telegram"
  data_json_wo = jsonencode({
    bot_token = ephemeral.vault_kv_secret_v2.alert_bot_telegram.data.bot_token
  })
  data_json_wo_version = 1
}

### Registry

### The registry's push/pull credential. `bcrypt_hash` is a computed
### attribute the random provider generates ONCE and keeps in state, unlike
### the `bcrypt()` function, which re-salts on every plan and would rewrite
### this secret (and restart the registry) on every apply.
###
### The registry reads htpasswd as a FILE at startup, so it cannot consume
### Vault dynamic credentials: rotating this means tainting the resource and
### letting the job restart. That is a deliberate step back from the
### short-lived-credential direction the rest of the cluster is moving in,
### accepted because the OCI distribution spec offers only htpasswd or a
### Docker-specific token server, and no OIDC.
resource "random_password" "registry_push" {
  length  = 32
  special = false
}

resource "vault_kv_secret_v2" "registry_auth" {
  mount = var.secret_mount
  name  = "default/registry/auth"
  data_json = jsonencode({
    username = "push"
    password = random_password.registry_push.result
    htpasswd = "push:${random_password.registry_push.bcrypt_hash}"
  })
}

### Hermes

resource "random_id" "hermes_api_server_key" {
  byte_length = 32
}

resource "vault_kv_secret_v2" "hermes_api_server" {
  mount = var.secret_mount
  name  = "default/hermes/api_server"
  data_json = jsonencode({
    key = random_id.hermes_api_server_key.b64_url
  })
}

### Hermes logs in to its runtime over SSH with one key pair and checks the
### runtime against the other. A job reads only its own prefix, so each gets
### the private half it needs and no more.
resource "tls_private_key" "hermes_runtime" {
  for_each  = toset(["client", "host", "ship_host"])
  algorithm = "ED25519"
}

resource "vault_kv_secret_v2" "hermes_runtime_client" {
  mount = var.secret_mount
  name  = "default/hermes/runtime_ssh"
  data_json = jsonencode({
    private_key = tls_private_key.hermes_runtime["client"].private_key_openssh
  })
}

resource "vault_kv_secret_v2" "hermes_runtime_host" {
  mount = var.secret_mount
  name  = "default/hermes-runtime/ssh"
  data_json = jsonencode({
    host_key = tls_private_key.hermes_runtime["host"].private_key_openssh
  })
}

resource "vault_kv_secret_v2" "hermes_ship_runtime_host" {
  mount = var.secret_mount
  name  = "default/hermes-ship-runtime/ssh"
  data_json = jsonencode({
    host_key = tls_private_key.hermes_runtime["ship_host"].private_key_openssh
  })
}

### One token per A2A caller, which is how Hermes tells them apart. Written twice
### because a job reads only its own prefix: agentgateway sends it, Hermes checks
### it, and the caller never sees it.
resource "random_id" "hermes_a2a" {
  for_each    = var.hermes_a2a_callers
  byte_length = 32
}

resource "vault_kv_secret_v2" "hermes_a2a" {
  mount = var.secret_mount
  name  = "default/hermes/a2a"
  data_json = jsonencode({
    peer_tokens = join(",", [for caller, token in random_id.hermes_a2a : "${caller}:${token.b64_url}"])
  })
}

resource "vault_kv_secret_v2" "agentgateway_hermes_a2a" {
  mount = var.secret_mount
  name  = "default/agentgateway/hermes-a2a"
  data_json = jsonencode({
    for caller, name in local.hermes_a2a_names : name => random_id.hermes_a2a[caller].b64_url
  })
}

### OpenObserve's AI agent. OpenObserve sends this secret in
### X-O2-Internal-Secret, and the agent refuses server-to-server calls without
### it. The nomad-workloads role grants each job read only under its own
### prefix, so it is written twice: for job openobserve, and for job
### openobserve-agent.
resource "random_password" "openobserve_agent_secret" {
  length  = 48
  special = false
}

resource "vault_kv_secret_v2" "openobserve_agent_secret" {
  mount = var.secret_mount
  name  = "default/openobserve/agent"
  data_json = jsonencode({
    secret = random_password.openobserve_agent_secret.result
  })
}

resource "vault_kv_secret_v2" "openobserve_agent" {
  mount = var.secret_mount
  name  = "default/openobserve-agent/agent"
  data_json = jsonencode({
    INTERNAL_SECRET = random_password.openobserve_agent_secret.result
  })
}

# The Postgres collector's pg_monitor login, under its job's own prefix.
resource "vault_kv_secret_v2" "otel_postgres_db_credentials" {
  mount = var.secret_mount
  name  = "default/otel-postgres/db"
  data_json = jsonencode({
    username = postgresql_role.role["otel_postgres"].name
    password = random_password.password["otel_postgres"].result
  })
}

# OpenFGA Postgres credentials, under the openfga job's own prefix.
resource "vault_kv_secret_v2" "openfga_db_credentials" {
  mount = var.secret_mount
  name  = "default/openfga/postgres"
  data_json = jsonencode({
    username = postgresql_role.role["openfga"].name
    password = random_password.password["openfga"].result
  })
}

### OpenFGA's preshared key. OpenObserve allows loopback URLs so its model
### provider can reach the llm-token-proxy sidecar, and that also lets its users
### point a webhook at OpenFGA on 127.0.0.1, so OpenFGA no longer runs keyless
### (spike:openobserve-model-provider/3). Written under both jobs' prefixes.
resource "random_password" "openfga_preshared_key" {
  length  = 48
  special = false
}

resource "vault_kv_secret_v2" "openfga_preshared_key" {
  mount = var.secret_mount
  name  = "default/openfga/preshared"
  data_json = jsonencode({
    key = random_password.openfga_preshared_key.result
  })
}

resource "vault_kv_secret_v2" "openobserve_openfga_key" {
  mount = var.secret_mount
  name  = "default/openobserve/openfga"
  data_json = jsonencode({
    key = random_password.openfga_preshared_key.result
  })
}

# Dex's Postgres credentials, under the dex job's own prefix.
resource "vault_kv_secret_v2" "dex_db_credentials" {
  mount = var.secret_mount
  name  = "default/dex/postgres"
  data_json = jsonencode({
    username = postgresql_role.role["dex"].name
    password = random_password.password["dex"].result
  })
}

### The secret OpenObserve presents to Dex as client `openobserve`. Written
### under both jobs' prefixes, because a bare `vault {}` reads only its own.
### Dex's other secret, its Vault client, comes from the infrastructure root
### at default/dex/vault-client.
resource "random_password" "dex_openobserve_client" {
  length  = 48
  special = false
}

resource "vault_kv_secret_v2" "dex_openobserve_client" {
  mount = var.secret_mount
  name  = "default/dex/openobserve-client"
  data_json = jsonencode({
    secret = random_password.dex_openobserve_client.result
  })
}

resource "vault_kv_secret_v2" "openobserve_dex_client" {
  mount = var.secret_mount
  name  = "default/openobserve/dex"
  data_json = jsonencode({
    secret = random_password.dex_openobserve_client.result
  })
}

### OpenViking
###
### Split across two prefixes on purpose. What the JOB reads sits under
### default/openviking/*, the nomad-workloads role's grant (it allows a job
### read only on secret/data/<namespace>/<job_id>/*, so a path belonging to
### another job renders 403 and the task never starts) -- the same
### copy-under-the-consumer shape as
### embark_registry_credentials. What the job must NOT read -- the seed and the
### humans' keys -- sits outside it, under default/openviking-seed/ and
### default/openviking-users/.

### The root key. It manages accounts and users through the Admin API and is
### what `auth_mode: "api_key"` authenticates ROOT against. It is NOT a human
### credential: people use their own per-user keys below.
resource "random_password" "openviking_root_key" {
  length  = 48
  special = false
}

### The seed every per-user key is derived from. One secret, so rotating it
### rotates every user key at once; the users themselves are unaffected.
resource "random_password" "openviking_user_seed" {
  length  = 48
  special = false
}

### The humans, and their keys.
###
### A key is NOT read back from the Admin API. OpenViking derives a seeded key
### as `sha256(user_id + NUL + seed)` wrapped in a base64url triple
### (`openviking/server/api_keys/new.py`, `legacy.py`), so Terraform computes
### the same value locally and the API call only has to REGISTER the user. That
### keeps the key in Vault and in state rather than in a response nobody kept,
### and makes `terraform apply` idempotent instead of minting a new key per run.
###
### The escape in the sha256 call below is a NUL byte, and it is load-bearing:
### it is the separator OpenViking joins on. Any other separator derives a key
### the server rejects, while `terraform apply` still succeeds and every gate
### stays green. Verified in both directions against the upstream code.
locals {
  # ONE ACCOUNT PER PERSON, not one account holding both.
  #
  # The account is the first segment of every stored path
  # (`/local/<account_id>/...`), so it is the only boundary that also covers the
  # two surfaces a person actually uploads through. Web Studio's add-resource
  # form ships prefilled with `viking://resources/`, and WebDAV builds that same
  # URI as a literal in server Python; neither consults
  # `user_config_defaults.add_targets`, so a per-user default target would have
  # left both sharing. Within an account `viking://resources` is still shared by
  # every user in it -- at one person per account that is a tree of one.
  openviking_people = toset(["jasper", "veerle"])

  # The account id IS the person's user id. Named separately because a key is
  # base64url(account).base64url(user).base64url(secret), and the two positions
  # carrying the same string is a decision, not a coincidence.
  openviking_accounts = { for user in local.openviking_people : user => user }

  # base64url with ALL padding stripped, per segment. Two traps, each of which
  # yields a key that looks right and is rejected:
  #   - trimsuffix(x, "=") removes ONE "="; a 64-char hex secret encodes with
  #     TWO padding characters, so this must be replace, not trimsuffix.
  #   - Terraform's base64encode uses the standard alphabet while OpenViking
  #     uses URL-safe, so "+" and "/" have to be translated.
  #
  # The secret takes the user id and the seed and NOT the account, matching
  # `derive_seeded_api_key_secret(user_id, seed)`. That is why moving everyone
  # into their own account re-homes each key without rotating its secret.
  openviking_b64url = {
    for k, v in merge(
      { for user, account in local.openviking_accounts : "account_${user}" => account },
      { for user in local.openviking_people : "user_${user}" => user },
      {
        for user in local.openviking_people :
        "secret_${user}" => sha256("${user}\u0000${random_password.openviking_user_seed.result}")
      },
    ) : k => replace(replace(replace(base64encode(v), "=", ""), "+", "-"), "/", "_")
  }

  openviking_user_keys = {
    for user in local.openviking_people :
    user => join(".", [
      local.openviking_b64url["account_${user}"],
      local.openviking_b64url["user_${user}"],
      local.openviking_b64url["secret_${user}"],
    ])
  }
}

resource "vault_kv_secret_v2" "openviking_root_key" {
  mount = var.secret_mount
  name  = "default/openviking/root"
  data_json = jsonencode({
    root_api_key = random_password.openviking_root_key.result
  })
}

### The seed is NOT in the resource above, and that is the whole point of this
### one. `default/openviking/*` is the prefix the nomad-workloads role grants
### the job, and seed + user_id derives any human's key offline, so a seed
### there would hand the service every key it must not hold. Nothing reads this
### path: the provisioner uses random_password directly and the job never wants
### it. It exists so an operator can re-derive a key by hand.
###
### Its own prefix rather than default/openviking-users/, where a person named
### `seed` in local.openviking_people would land on this exact path. Two
### resources writing one path is not an error in Vault, it is last-writer-wins
### and a diff that never settles.
resource "vault_kv_secret_v2" "openviking_seed" {
  mount = var.secret_mount
  name  = "default/openviking-seed/seed"
  data_json = jsonencode({
    seed = random_password.openviking_user_seed.result
  })
}

### One entry per human. Under `default/openviking-users/` for two reasons that
### both matter: the `developer` policy grants `secret/data/default/*`, so the
### deploying identity can write these, and the path sits OUTSIDE
### `default/openviking/*`, which is the prefix the nomad-workloads role grants
### the job. Vault's trailing glob is a literal prefix match, so
### `default/openviking-users/` is not covered by it and the service cannot
### read the humans' keys. This says nothing about person-to-person access:
### `developer` covers all of `default/*`, so anyone holding it reads everyone.
###
### `role` is the constant "admin" because POST /accounts makes its
### admin_user_id the account's first user with that role, and set_user_role
### only ever promotes. An account of one has no USER-only shape available, and
### ADMIN there grants nothing over any other account.
resource "vault_kv_secret_v2" "openviking_user_keys" {
  for_each = local.openviking_user_keys
  mount    = var.secret_mount
  name     = "default/openviking-users/${each.key}"
  data_json = jsonencode({
    account = local.openviking_accounts[each.key]
    user    = each.key
    role    = "admin"
    api_key = each.value
  })
}

### NO HERMES OPENVIKING KEY. It mints its own Vault identity token.
###
### This used to be a copy of JASPER's derived key under hermes's KV prefix,
### because OpenViking isolates user scopes absolutely and an agent with its own
### account could never see its principal's. That reasoning still holds, and it
### is now expressed in Vault instead: hermes's identity-token role publishes
### `ov_account: jasper` (infrastructure/oidc.tf), so its writes still land in
### jasper's account, and its token expires in 12h rather than never.
###
### What changed is revocation. Revoking hermes used to mean rotating the seed,
### which rotated jasper too. It is now deleting one entry from
### `var.vault_openviking_workloads`.

resource "vault_kv_secret_v2" "openviking_db_credentials" {
  mount = var.secret_mount
  name  = "default/openviking/db"
  data_json = jsonencode({
    username = postgresql_role.role["openviking"].name
    password = random_password.password["openviking"].result
  })
}

### ov-dash

### The key that signs ov-dash's session cookies. 48 bytes rather than the
### schema's 32-character floor, and generated here rather than by hand: the
### cookie names an in-memory session and nothing else, so rotating this signs
### everyone out and costs no stored data.
###
### `special = false` because this is rendered into an env file, where a `$` or
### a quote would be re-interpreted by the shell that sources it.
resource "random_password" "ov_dash_session_secret" {
  length  = 48
  special = false
}

resource "vault_kv_secret_v2" "ov_dash_config" {
  mount = var.secret_mount
  name  = "default/ov-dash/config"
  data_json = jsonencode({
    session_secret = random_password.ov_dash_session_secret.result
  })
}

### OpenObserve's root user, rendered into the job from Vault. OpenObserve
### refuses a password without a lowercase letter, an uppercase letter, a digit
### and a symbol. The symbols are limited to two that an env file and a basic
### auth header pass through unchanged.
resource "random_password" "openobserve_root" {
  length           = 32
  min_upper        = 1
  min_lower        = 1
  min_numeric      = 1
  min_special      = 1
  override_special = "-_"
}

resource "vault_kv_secret_v2" "openobserve_root" {
  mount = var.secret_mount
  name  = "default/openobserve/root"
  data_json = jsonencode({
    email    = "root@lab.orangecluster.nl"
    password = random_password.openobserve_root.result
  })
}

### Alloy's ingest-only OpenObserve token, patched into the KV path the
### infrastructure root writes with a placeholder. The script mints the token
### once and finds it on every later run, so running on every apply is safe,
### and it puts a fresh token back after a wipe of the openobserve_data volume,
### which changes nothing Terraform can see. The value goes from OpenObserve
### into `vault kv patch` through a pipe: it never reaches state, output or a
### command line. To rotate, change "alloy" to a new name, apply, wait for
### every Alloy to restart, then disable the old token (docs in
### .okf/components/openobserve.md).
resource "terraform_data" "openobserve_alloy_token" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve, null_resource.firewall]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_mint_ingest_token.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "default/alloy/openobserve",
      "alloy",
    ])
  }
}

### Alloy's token again, copied into the host metrics collector's own KV path.
### The script finds the existing "alloy" token and mints nothing. It runs after
### openobserve_alloy_token: after a wipe of openobserve_data, two runs in
### parallel would both find no token and both POST, and the second gets 400.
### Rotating Alloy's token means renaming it here too.
resource "terraform_data" "openobserve_otel_hostmetrics_token" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve, null_resource.firewall, terraform_data.openobserve_alloy_token]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_mint_ingest_token.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "default/otel-hostmetrics/openobserve",
      "alloy",
    ])
  }
}

### Same shape and ordering, for the MacBook's agents.
resource "terraform_data" "openobserve_macbook_token" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve, null_resource.firewall, terraform_data.openobserve_alloy_token]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_mint_ingest_token.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "default/macbook-observability/openobserve",
      "alloy",
    ])
  }
}

### The Postgres collector's copy of Alloy's token. Its job runs in this root,
### so this root writes the placeholder the mint script patches (ADR 0044):
### `vault kv patch` fails on a path that does not exist.
resource "vault_kv_secret_v2" "otel_postgres_openobserve" {
  mount = var.secret_mount
  name  = "default/otel-postgres/openobserve"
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

### Same shape and ordering as openobserve_otel_hostmetrics_token above.
resource "terraform_data" "openobserve_otel_postgres_token" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve, null_resource.firewall, terraform_data.openobserve_alloy_token]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_mint_ingest_token.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      vault_kv_secret_v2.otel_postgres_openobserve.name,
      "alloy",
    ])
  }
}

### The openobserve-dataset-feeder job's login: a service account that may read
### traces and write three datasets. Placeholders, which the script below replaces.
resource "vault_kv_secret_v2" "openobserve_dataset_feeder_login" {
  mount = var.secret_mount
  name  = "default/openobserve-dataset-feeder/openobserve"
  data_json = jsonencode({
    user  = "unset"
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

### After the evals push, which makes the dataset the role names.
resource "terraform_data" "openobserve_dataset_feeder_login" {
  triggers_replace = timestamp()

  depends_on = [terraform_data.openobserve_evals]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_mint_service_login.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      vault_kv_secret_v2.openobserve_dataset_feeder_login.name,
      "dataset-feeder@lab.orangecluster.nl",
      "dataset_feeder",
      "dataset:_all_default=AllowList",
      "traces:default=AllowGet",
      "dataset:@${local.openviking_calls_dataset}=AllowGet",
      "dataset:@${local.openviking_calls_dataset}=AllowPut",
      "dataset:@${local.guard_prompts_dataset}=AllowGet",
      "dataset:@${local.guard_prompts_dataset}=AllowPut",
      "dataset:@${local.loop_judgements_dataset}=AllowGet",
      "dataset:@${local.loop_judgements_dataset}=AllowPut",
    ])
  }
}

### Prometheus's remote_write token, minted the same way as Alloy's above.
resource "terraform_data" "openobserve_prometheus_token" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve, null_resource.firewall]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_mint_ingest_token.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "default/prometheus/openobserve",
      "prometheus",
    ])
  }
}

### SeaweedFS keys, one per job that holds one. A job with
### a bare `vault {}` reads only `default/<job id>/*`, so each key sits under
### its job's own prefix.
resource "vault_kv_secret_v2" "seaweedfs_credentials" {
  for_each = toset(["registry", "openviking"])
  mount    = var.secret_mount
  name     = "default/${each.key}/seaweedfs"
  data_json = jsonencode({
    access_key = aws_iam_access_key.seaweedfs[each.key].id
    secret_key = aws_iam_access_key.seaweedfs[each.key].secret
  })
}

### Read by `backup-s3` in the infrastructure root, which applies first and
### cannot reference this root, so the job reads it through Vault at run time.
### On a rebuild from scratch the backup fails until this root has applied.
resource "vault_kv_secret_v2" "backup_s3_seaweedfs_credentials" {
  mount = var.secret_mount
  name  = "default/backup-s3/seaweedfs"
  data_json = jsonencode({
    access_key = aws_iam_access_key.seaweedfs_backup.id
    secret_key = aws_iam_access_key.seaweedfs_backup.secret
  })
}

### Read by `restore-s3` in the infrastructure root, by path, at dispatch.
resource "vault_kv_secret_v2" "restore_seaweedfs_credentials" {
  mount = var.secret_mount
  name  = "default/restore-s3/seaweedfs"
  data_json = jsonencode({
    access_key = aws_iam_access_key.seaweedfs_restore.id
    secret_key = aws_iam_access_key.seaweedfs_restore.secret
  })
}

### agentgateway's virtual keys (var.agentgateway_virtual_keys), under its own
### prefix because the gateway has to know every key it accepts.
resource "random_password" "agentgateway_virtual_key" {
  for_each = var.agentgateway_virtual_keys

  length  = 48
  special = false
}

resource "vault_kv_secret_v2" "agentgateway_virtual_key" {
  for_each = var.agentgateway_virtual_keys

  mount = var.secret_mount
  name  = "default/agentgateway/keys/${each.key}"
  data_json = jsonencode({
    API_KEY = "sk-agw-${random_password.agentgateway_virtual_key[each.key].result}"
  })
}

### Hermes's decision plugin takes HTTPS only, so it cannot use the llm-token-proxy. A
### job reads only its own prefix, so this is a copy.
resource "vault_kv_secret_v2" "hermes_approvals" {
  mount     = var.secret_mount
  name      = "default/hermes/approvals"
  data_json = jsonencode({ API_KEY = jsondecode(vault_kv_secret_v2.agentgateway_virtual_key["hermes-approvals"].data_json).API_KEY })
}

### The cluster maintainer runs on a RISC-V board without Vault, so a playbook
### (bootstrap/playbooks/configure_cluster_maintainer.yml) copies these there. Each
### name in a program's secret is the name of a file in that program's folder.
###
### One token per caller of each program: a program reads its own callers file, so
### with one token for all it could pose as a caller at the next program.
resource "random_id" "cluster_maintainer_a2a" {
  for_each    = toset(flatten([for program, callers in local.cluster_maintainer_callers : [for caller in callers : "${program}/${caller}"]]))
  byte_length = 32
}

resource "vault_kv_secret_v2" "cluster_maintainer" {
  for_each = local.cluster_maintainer_callers

  mount = var.secret_mount
  name  = "default/cluster-maintainer/${each.key}"
  data_json = jsonencode(merge(
    {
      callers       = join("", [for caller in each.value : "${caller}:${random_id.cluster_maintainer_a2a["${each.key}/${caller}"].b64_url}\n"])
      gateway-token = jsondecode(vault_kv_secret_v2.agentgateway_virtual_key["cluster-${each.key}"].data_json).API_KEY
    },
    each.key != "orchestrator" ? {} : {
      for program in ["diagnostician", "maintainer"] :
      "${program}-token" => random_id.cluster_maintainer_a2a["${program}/orchestrator"].b64_url
    },
    each.key != "orchestrator" ? {} : { report-secret = random_id.cluster_maintainer_report.b64_url },
    each.key != "diagnostician" ? {} : { report-secret = random_id.cluster_diagnosis_report.b64_url },
    each.key != "analyst" ? {} : { report-secret = random_id.cluster_trace_report.b64_url },
  ))
}

### The orchestrator signs its reports with this, and Hermes checks them.
resource "random_id" "cluster_maintainer_report" {
  byte_length = 32
}

resource "vault_kv_secret_v2" "hermes_maintainer_report" {
  mount     = var.secret_mount
  name      = "default/hermes/maintainer-report"
  data_json = jsonencode({ secret = random_id.cluster_maintainer_report.b64_url })
}

### The diagnostician signs with another one. Hermes puts what the first one signs in
### the operator's chat as the operator's own words, and a log line can steer a
### diagnosis (ADR 0077).
resource "random_id" "cluster_diagnosis_report" {
  byte_length = 32
}

resource "vault_kv_secret_v2" "hermes_diagnosis_report" {
  mount     = var.secret_mount
  name      = "default/hermes/diagnosis-report"
  data_json = jsonencode({ secret = random_id.cluster_diagnosis_report.b64_url })
}

### The analyst signs with a third one: a trace can steer its report too.
resource "random_id" "cluster_trace_report" {
  byte_length = 32
}

resource "vault_kv_secret_v2" "hermes_trace_report" {
  mount     = var.secret_mount
  name      = "default/hermes/trace-report"
  data_json = jsonencode({ secret = random_id.cluster_trace_report.b64_url })
}

### .github/workflows/hermes-event.yaml signs GitHub's events with this. The policy
### `hermes-event` of the infrastructure root names its path.
resource "random_id" "github_triage" {
  byte_length = 32
}

resource "vault_kv_secret_v2" "hermes_github_triage" {
  mount     = var.secret_mount
  name      = "default/hermes/github-triage"
  data_json = jsonencode({ secret = random_id.github_triage.b64_url })
}

### Hermes signs its own requests for a build with this (github_ship.py).
resource "random_id" "github_ship" {
  byte_length = 32
}

resource "vault_kv_secret_v2" "hermes_github_ship" {
  mount     = var.secret_mount
  name      = "default/hermes/github-ship"
  data_json = jsonencode({ secret = random_id.github_ship.b64_url })
}

### The same tokens for agentgateway, which shows them to the programs.
resource "vault_kv_secret_v2" "agentgateway_cluster_maintainer_a2a" {
  mount = var.secret_mount
  name  = "default/agentgateway/cluster-maintainer-a2a"
  data_json = jsonencode({
    for key, name in local.cluster_maintainer_a2a_names : name => random_id.cluster_maintainer_a2a[key].b64_url
  })
}

### The diagnostician's OpenObserve login. Placeholders, which the script below
### replaces. It may not read traces, which hold every gateway caller's prompts.
resource "vault_kv_secret_v2" "openobserve_cluster_diagnostician_login" {
  mount = var.secret_mount
  name  = "default/cluster-maintainer/openobserve"
  data_json = jsonencode({
    user  = "unset"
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

resource "terraform_data" "openobserve_cluster_diagnostician_login" {
  triggers_replace = timestamp()

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_mint_service_login.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      vault_kv_secret_v2.openobserve_cluster_diagnostician_login.name,
      "cluster-diagnostician@lab.orangecluster.nl",
      "cluster_diagnostician",
      "logs:nomad=AllowGet",
      "logs:journal=AllowGet",
      "metrics:_all_default=AllowGet",
    ])
  }
}

### The analyst's OpenObserve login. It reads the traces, which hold every gateway
### caller's prompts, and the scores that evaluations gave them. It also makes
### evaluations of its own. It cannot change the operator's, as long as no grant here
### is AllowPut or AllowDelete on _all_default. AllowList is for finding an id by name.
resource "vault_kv_secret_v2" "openobserve_cluster_analyst_login" {
  mount = var.secret_mount
  name  = "default/cluster-maintainer/openobserve-analyst"
  data_json = jsonencode({
    user  = "unset"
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

### After the evals push, which makes the dataset and the prompt folder the role names.
resource "terraform_data" "openobserve_cluster_analyst_login" {
  triggers_replace = timestamp()

  depends_on = [terraform_data.openobserve_evals]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_mint_service_login.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      vault_kv_secret_v2.openobserve_cluster_analyst_login.name,
      "cluster-analyst@lab.orangecluster.nl",
      "cluster_analyst",
      "traces:default=AllowGet",
      "logs:_llm_scores=AllowGet",
      "dataset:_all_default=AllowList",
      "dataset:@analyst_items=AllowGet",
      "dataset:@analyst_items=AllowPut",
      "score_config:_all_default=AllowPost",
      "scorer:_all_default=AllowPost",
      "scorer:_all_default=AllowGet",
      "experiment:_all_default=AllowPost",
      "experiment:_all_default=AllowGet",
      "experiment:_all_default=AllowList",
      "provider:_all_default=AllowList",
      "provider:@agentgateway=AllowGet",
      "pfolder:_all_default=AllowList",
      "pfolder:@analyst=AllowPost",
      "pfolder:@analyst=AllowGet",
      "pfolder:@analyst=AllowPut",
      "pfolder:@analyst=AllowList",
      "playground:_all_default=AllowPost",
    ])
  }
}

### Encrypts the UI's session cookie. A new value signs everyone out.
resource "random_id" "agentgateway_cookie" {
  byte_length = 32
}

resource "vault_kv_secret_v2" "agentgateway_session" {
  mount = var.secret_mount
  name  = "default/agentgateway/session"
  data_json = jsonencode({
    cookie_secret = random_id.agentgateway_cookie.hex
  })
}
