data "consul_service" "seaweedfs" {
  name       = "seaweedfs"
  datacenter = "localstack"
}

data "consul_service" "postgres" {
  name       = "postgres-db"
  datacenter = "localstack"
}

ephemeral "vault_kv_secret_v2" "seaweedfs_admin" {
  mount = var.secret_mount
  name  = "default/seaweedfs/admin"
}

ephemeral "vault_kv_secret_v2" "postgres_admin" {
  mount = var.secret_mount
  name  = "default/postgres/localstack"
}

### Nomad's OIDC issuer (F10). The memex server trusts it, and it must be
### byte-identical to what Nomad advertises or provider selection fails.
### Hermes was the second consumer until it moved to openviking, which
### authenticates with an API key instead of a workload-identity JWT.
locals {
  nomad_oidc_issuer = "https://nomad.lab.orangecluster.nl"

  ### Vault's `lab` OIDC provider, for HUMAN logins. Byte-identical to what
  ### Vault advertises and to the issuer in the human's client config, or
  ### provider selection by `iss` fails.
  vault_oidc_issuer = "https://vault.lab.orangecluster.nl/v1/identity/oidc/provider/lab"
}

### The cross-root channel. The memex OIDC client is created in the
### infrastructure root; this reads its client_id back by static name, with no
### remote-state link. A public client returns an empty client_secret rather
### than erroring.
data "vault_identity_oidc_client_creds" "memex" {
  name = "memex"
}

### Same channel for the Hermes dashboard's public client. Apply the
### infrastructure root first: this read fails until that client exists.
data "vault_identity_oidc_client_creds" "hermes_dashboard" {
  name = "hermes-dashboard"
}

### Firewall rules for application services
locals {
  firewall_rules = {
    # ov-dash on orangepi4a, in the room phoenix left. Single caller: .30 is
    # HAProxy, which is the only way to this dashboard. Its own host is absent
    # deliberately -- orangepi4a's Consul agent checks the service at a
    # locally-assigned address, and ufw's before-input accepts `-i lo`
    # unconditionally, so that check never reaches these rules.
    #
    # No rule is needed in the other direction. ov-dash dials OpenViking on
    # 192.168.2.50:1933, and the openviking entry below now admits .29.
    ov_dash = {
      host     = "192.168.2.29"
      ssh_user = "orangepi"
      rules    = ["allow from 192.168.2.30 to any port 4182 proto tcp"]
    }
    # Hermes on radxa. A rule admitting .46 to 8642 was memex reaching the
    # gateway; .46 is embark's now and nothing there dials 8642. These rules
    # only add, so removing that line here left the ufw rule on radxa: delete
    # it by hand with `sudo ufw delete allow from 192.168.2.46 to any port
    # 8642 proto tcp`.
    #
    # 9119 is the dashboard Hermes Desktop signs into, reached only through
    # HAProxy.
    hermes = {
      host     = "192.168.2.50"
      ssh_user = "radxa"
      rules = [
        "allow from 192.168.2.30 to any port 8642 proto tcp",
        "allow from 192.168.2.30 to any port 9119 proto tcp",
      ]
    }
    # Loki on ubuntu (rpi4b) — cluster nodes only. Alloy is a system job, so
    # it ships from every node and each node address must stay on this list;
    # dropping one stops that node's logs silently. 192.168.2.30 doubles as the
    # HAProxy edge, which is how browsers reach Loki. The push and query APIs
    # have no authentication, so the LAN-wide rule is gone.
    loki = {
      host     = "192.168.2.47"
      ssh_user = "raspberry"
      rules = [
        "allow from 192.168.2.30 to any port 3100 proto tcp",
        "allow from 192.168.2.29 to any port 3100 proto tcp",
        "allow from 192.168.2.46 to any port 3100 proto tcp",
        "allow from 192.168.2.47 to any port 3100 proto tcp",
        "allow from 192.168.2.50 to any port 3100 proto tcp",
      ]
    }
    # Tempo on ubuntu (rpi4b), colocated with the rest of the observability
    # stack. Same shape as the loki rule above and for the same reason: any
    # workload on any node may export traces, so every node address has to
    # stay on the OTLP list. 3200 is the query API, which only Grafana (same
    # host) and the HAProxy edge dial. Like Loki, none of these APIs
    # authenticate, so nothing here is LAN-wide.
    tempo = {
      host     = "192.168.2.47"
      ssh_user = "raspberry"
      rules = [
        "allow from 192.168.2.47 to any port 3200 proto tcp",
        "allow from 192.168.2.30 to any port 3200 proto tcp",
        "allow from 192.168.2.30 to any port 4317 proto tcp",
        "allow from 192.168.2.29 to any port 4317 proto tcp",
        "allow from 192.168.2.46 to any port 4317 proto tcp",
        "allow from 192.168.2.47 to any port 4317 proto tcp",
        "allow from 192.168.2.50 to any port 4317 proto tcp",
        "allow from 192.168.2.30 to any port 4318 proto tcp",
        "allow from 192.168.2.29 to any port 4318 proto tcp",
        "allow from 192.168.2.46 to any port 4318 proto tcp",
        "allow from 192.168.2.47 to any port 4318 proto tcp",
        "allow from 192.168.2.50 to any port 4318 proto tcp",
      ]
    }
    # embark on jetson-orin-nano. Three named callers, not the cluster: embark
    # is reached through Bifrost (`embark/embedding`), so radxa is the only
    # node that dials the model routes and a direct consumer would have to be
    # added here on purpose. jetson-orin-nano admits itself because its own
    # Consul agent runs the health check against this address. .47 is
    # Prometheus scraping /metrics, which serves without a credential
    # (EMBARK_AUTH__GUARD_METRICS in services/embark.hcl), so this list is
    # what stands in front of it -- but these rules only ADD, and a wider rule
    # for port 8000 would outrank every one of them. memex left such a rule on
    # this host and port once (see the comment above null_resource.firewall);
    # it was gone when checked on 2026-11-24.
    embark = {
      host     = "192.168.2.46"
      ssh_user = "localstack"
      rules = [
        "allow from 192.168.2.50 to any port 8000 proto tcp",
        "allow from 192.168.2.46 to any port 8000 proto tcp",
        "allow from 192.168.2.47 to any port 8000 proto tcp",
      ]
    }
    # OCI registry on ubuntu (rpi4b). Single-caller shape: only HAProxy on
    # firebat dials it, because podman and docker refuse a plain-HTTP
    # registry and no node manages registries.conf, so the edge is the only
    # way in. Port 5001 is the unauthenticated debug/health listener and is
    # deliberately absent: ubuntu's own Consul agent checks it over
    # loopback, so nothing off-node should reach it.
    registry = {
      host     = "192.168.2.47"
      ssh_user = "raspberry"
      rules    = ["allow from 192.168.2.30 to any port 5000 proto tcp"]
    }
    # Bifrost LLM gateway on radxa-dragon-q6a — single OpenAI-compatible endpoint for all agent consumers (ADR-001)
    bifrost = {
      host     = "192.168.2.50"
      ssh_user = "radxa"
      rules = [
        "allow from 192.168.0.0/16 to any port 8080 proto tcp",
      ]
    }
    # Dash (landing page) on radxa-dragon-q6a (L3), colocated with
    # oauth2-proxy. oauth2-proxy reaches it over loopback
    # (127.0.0.1:8000), which never crosses this firewall; this rule is
    # the single-caller shape from infrastructure/services.tf's
    # oauth2_proxy rule, admitting only this same host in case that
    # ever changes.
    dash = {
      host     = "192.168.2.50"
      ssh_user = "radxa"
      rules    = ["allow from 192.168.2.50 to any port 8000 proto tcp"]
    }
    # OpenViking on radxa-dragon-q6a. Three named callers, not the LAN: this
    # was briefly `192.168.0.0/16` because headless clients had no route in at
    # all, and HAProxy fronting 1933 as openviking-api.lab.orangecluster.nl is
    # what made that unnecessary. .30 is HAProxy, .47 is Prometheus scraping
    # /metrics.
    #
    # 192.168.2.50 is this same host, and it stays for the reason the `dash`
    # entry above keeps its twin. Its caller used to be the colocated
    # oauth2-proxy, which is gone; hermes now dials 192.168.2.50:1933 and
    # reaches it over lo, because it runs `network_mode = "host"` on this node.
    # So the rule admits nothing today. It is here in case that ever changes,
    # and dropping it would trade a live single-caller grant for a comment,
    # which is not a trip-wire.
    #
    # This port is NOT unauthenticated. Under auth_mode oidc every call needs a
    # Vault-signed token -- /api/v1/fs/ls without one is a 401 -- so the edge is
    # not the only thing standing here.
    #
    # What IS open without a token, measured against the live service rather
    # than assumed: /ready, /health, /bot/v1/health, /docs, /openapi.json (the
    # full 113-path schema) and /metrics, which has no auth dependency and is
    # now enabled. That is why .47 is on this list and why narrowing it
    # mattered: those callers can read the metrics, the LAN cannot. The Studio
    # bundle was on that list until OPENVIKING_WEB_STUDIO_DIR unmounted it.
    openviking = {
      host     = "192.168.2.50"
      ssh_user = "radxa"
      rules = [
        "allow from 192.168.2.50 to any port 1933 proto tcp",
        "allow from 192.168.2.30 to any port 1933 proto tcp",
        "allow from 192.168.2.47 to any port 1933 proto tcp",
        "allow from 192.168.2.29 to any port 1933 proto tcp",
      ]
    }
    # driftwatch on radxa. Two callers and no edge: .47 is Prometheus reading
    # /metrics, and .50 is radxa's own Consul agent running the health check
    # against this address. Nothing else has any reason to reach it -- the
    # numbers are published through Prometheus, not through this port.
    #
    # No rule is needed in the other direction: driftwatch dials embark on
    # 192.168.2.46:8000, and the embark entry above already admits .50.
    driftwatch = {
      host     = "192.168.2.50"
      ssh_user = "radxa"
      rules = [
        "allow from 192.168.2.50 to any port 8010 proto tcp",
        "allow from 192.168.2.47 to any port 8010 proto tcp",
      ]
    }
  }
}

# ONE-WAY. Each rule is `ufw allow`, run once on create, and there is no
# destroy provisioner: deleting an entry above destroys the Terraform resource
# and leaves the rule live on the host. Narrowing a rule set is therefore two
# steps, and `terraform apply` is only the first -- finish it by hand:
#
#   ssh <ssh_user>@<host> sudo ufw status numbered
#   ssh <ssh_user>@<host> sudo ufw delete <n>     # highest number first
#
# The memex entry that used to sit above opened port 8000 LAN-wide on
# jetson-orin-nano. It outlived the job by a fortnight and silently subsumed
# every narrower rule embark added to the same port.
resource "null_resource" "firewall" {
  for_each = local.firewall_rules

  triggers = {
    rules = jsonencode(each.value.rules)
    host  = each.value.host
  }

  provisioner "remote-exec" {
    connection {
      host        = each.value.host
      user        = each.value.ssh_user
      private_key = file("${path.root}/../../.ssh/id_rsa")
    }

    inline = [for rule in each.value.rules : "sudo ufw ${rule}"]
  }
}

### Hermes
resource "nomad_job" "hermes" {
  jobspec = templatefile(
    "${path.module}/services/hermes.hcl",
    {
      hermes_hostname = "radxa-dragon-q6a"
      hermes_host     = "192.168.2.50"
      hermes_version  = "0.23.4-2"

      # Must equal the infrastructure root's `hermes_dashboard_redirect_url`
      # (oidc.tf) minus /auth/callback. Nothing links the two roots but this.
      hermes_dashboard_public_url     = "https://hermes-gateway.lab.orangecluster.nl"
      hermes_dashboard_oidc_client_id = data.vault_identity_oidc_client_creds.hermes_dashboard.client_id
      vault_oidc_issuer               = local.vault_oidc_issuer

      # Branch, tag, or full commit SHA — pin to a SHA for reproducibility.
      external_skills_jasperhg90_ref = "main"
      openviking_host                = "192.168.2.50"
      # Must equal the ov_account this job's identity-token role emits, set in
      # the INFRASTRUCTURE root (var.vault_openviking_workloads). Two roots,
      # two states, so nothing links them but this comment: change one and the
      # job authenticates as one account while telling itself it is another.
      openviking_account = "lab"
      openviking_user    = "jasper"

      # Hermes talks to a loopback sidecar, not to OpenViking. Its endpoint has
      # to be constant for the life of the process (a running process cannot
      # have its environment changed) while the token behind it rotates every
      # few minutes, which is exactly what the sidecar exists to reconcile.
      openviking_proxy_port = 1934
      # Hermes requires the key to be set; the sidecar strips whatever arrives
      # and substitutes the real token, so this value never reaches OpenViking.
      openviking_proxy_placeholder = "unused-the-sidecar-supplies-the-token"
      ov_auth_proxy_script         = file("${path.module}/services/hermes/ov_auth_proxy.py")
      github_secret                = "${var.secret_mount}/data/default/hermes/github"
      telegram_secret              = "${var.secret_mount}/data/default/hermes/telegram"
      email_secret                 = "${var.secret_mount}/data/default/hermes/email"
      nomad_secret                 = "${var.secret_mount}/data/default/hermes/nomad"
      api_server_secret            = vault_kv_secret_v2.hermes_api_server.path
      bifrost_key_secret           = vault_kv_secret_v2.bifrost_hermes_key.path
      telegram_allowed_users       = var.telegram_allowed_users
      hermes_email_address         = var.hermes_email_address
      hermes_digest_email          = var.hermes_digest_email
      soul_md                      = file("${path.module}/services/hermes/SOUL.md")
      skills = {
        for f in fileset("${path.module}/services/hermes/skills", "**/SKILL.md") :
        trimsuffix(f, "/SKILL.md") => file("${path.module}/services/hermes/skills/${f}")
      }
    }
  )
  # Explicit dependency on the issued-key secret so terraform only deploys
  # Hermes after the Bifrost virtual key exists in Vault (operator-required).
  depends_on = [vault_kv_secret_v2.bifrost_hermes_key]
}

### Loki — central log aggregator on ubuntu (rpi4b), SeaweedFS-backed
### Takes no secret path: loki exchanges its Workload Identity JWT through
### the credential_process helper instead of being handed a key. Its role is
### in SeaweedFS's IAM config (infrastructure root, local.seaweedfs_iam), and
### the static key at default/loki/seaweedfs stays provisioned as a rollback
### path that is not rendered into the job.
resource "nomad_job" "loki" {
  jobspec = templatefile(
    "${path.module}/services/loki.hcl",
    { s3_host = data.consul_service.seaweedfs.service[0].node_address }
  )
}

### Tempo — trace store on ubuntu (rpi4b), SeaweedFS-backed.
###
### Takes no secret path: tempo exchanges its Workload Identity JWT for
### SeaweedFS credentials through its `tempo` role (infrastructure root,
### local.seaweedfs_iam) rather than being handed a key. The static key at
### default/tempo/seaweedfs stays provisioned as a rollback path that is not
### rendered into the job.
resource "nomad_job" "tempo" {
  jobspec = templatefile(
    "${path.module}/services/tempo.hcl",
    { s3_host = data.consul_service.seaweedfs.service[0].node_address }
  )
}

### OCI registry — container images and, via KitOps ModelKits, model
### weights. Blobs live in the `registry` SeaweedFS bucket, so this belongs in
### this root alongside Loki and Tempo.
###
### Runs on ubuntu. It holds no local state, so placement is a capacity
### question, and firebat -- HAProxy's own node, which would have made the
### proxy hop loopback -- had no CPU headroom left behind Postgres.
###
### Every client reaches it through registry.lab.orangecluster.nl. The edge
### is required rather than optional: podman and docker refuse a plain-HTTP
### registry, and no node manages registries.conf, so TLS termination at
### HAProxy is what makes clients trust it at all. The stale LAN-wide rule
### for 5000/5001 that predated this job is removed in the infrastructure
### root, replaced by the single-caller rule in local.firewall_rules above.
### Keeps registry_auth_secret but takes no S3 key: the htpasswd still comes
### from Vault, while SeaweedFS credentials come from the credential_process
### helper through the `registry` role (infrastructure root,
### local.seaweedfs_iam). The static key at default/registry/seaweedfs stays
### provisioned as a rollback path that is not rendered into the job.
resource "nomad_job" "registry" {
  jobspec = templatefile(
    "${path.module}/services/registry.hcl",
    {
      registry_auth_secret = vault_kv_secret_v2.registry_auth.path
      s3_host              = data.consul_service.seaweedfs.service[0].node_address
    }
  )
}

### embark — OpenAI-compatible embedding and reranker serving.
###
### Models are NOT baked into the image. Each is a KitOps ModelKit in the
### cluster registry, pulled by a prestart task into the embark_data host
### volume. services/embark/models.json is the single source of truth for
### which ones: it drives both the pull and what embark is told to serve, so
### the two cannot drift. Round-tripped through jsondecode/jsonencode so a
### syntax error fails `terraform plan` rather than reaching the job, the same
### guard memex's auth_keys.json gets.
###
### config.toml is NOT round-tripped, because Terraform has no tomldecode: a
### typo there reaches the job and fails at embark's own startup validation
### instead of at plan time. That is why [models] lives in the JSON and only
### embark's own settings live in the TOML.
locals {
  embark_registry = "registry.lab.orangecluster.nl"

  # Served name -> ModelKit reference in the registry.
  embark_models = jsondecode(file("${path.module}/services/embark/models.json"))

  # Served name -> where the prestart task unpacks it. EMBARK_MODELS merges
  # with config.toml per key rather than replacing it (embark's docs are
  # explicit that no env var can unset a key the file declares).
  embark_models_env = jsonencode({
    for name, _ in local.embark_models : name => "/var/lib/embark/artifacts/${name}"
  })

  # The work list services/embark/pull.sh reads: one record per line, served
  # name then full registry reference. Data only -- the pull logic itself is
  # that script, not a string assembled here.
  embark_models_list = join("\n", [
    for name, ref in local.embark_models : "${name} ${local.embark_registry}/${ref}"
  ])
}

### Runs on jetson-orin-nano, the node memex used to hold.
resource "nomad_job" "embark" {
  jobspec = templatefile(
    "${path.module}/services/embark.hcl",
    {
      # Target node. embark is built for the Orin Nano's GPU.
      embark_hostname = "jetson-orin-nano"
      embark_host     = "192.168.2.46"
      # NOT the image embark's release workflow publishes. That one is the
      # portable build and carries the CPU onnxruntime wheel, and config.toml
      # asks for CUDA. Built and pushed by hand; see services/embark/README.md.
      # The `-1` is a build revision on top of base v0.1.0, not an upstream
      # version: nothing publishes embark:v0.1.0-1.
      embark_image = "ghcr.io/jasperhg90/embark-jetson:v0.2.4"

      registry_host = local.embark_registry
      # embark's OWN copy of the registry credential. The nomad-workloads
      # role grants a job read only under secret/data/default/<job_id>/*,
      # so reading the registry's own path would 403.
      registry_auth_secret = vault_kv_secret_v2.embark_registry_credentials.path
      embark_auth_secret   = vault_kv_secret_v2.embark_auth.path

      embark_models = local.embark_models_env
      models_list   = local.embark_models_list
      pull_script   = file("${path.module}/services/embark/pull.sh")
      config_toml   = file("${path.module}/services/embark/config.toml")

      # Node-local Alloy, not Tempo directly: embark should not have to know
      # where the trace backend lives. 4319, not 4317: Alloy's receiver cannot
      # use the default port, because tempo and phoenix already hold it on
      # their own nodes and Alloy is a system job. See its `network` block in
      # deployments/infrastructure/services/alloy.hcl.
      otlp_endpoint = "http://127.0.0.1:4319"
      redis_host    = "192.168.2.50"
    }
  )
}

### OpenViking's config lives in services/openviking/ov.conf.json, not inline
### in the jobspec, the same shape memex's auth_keys.json and dash's tiles.json
### already use. Two guarantees come out of that: a syntax error fails
### `terraform plan` instead of reaching the service, and
### scripts/check_openviking_config.py parses real JSON rather than a heredoc.
###
### Two kinds of token, and only one is ours. `${...}` is substituted here by
### templatefile, which ERRORS on a token with no matching variable, so a typo
### cannot reach the service as a literal. `{{ ... }}` entries are opaque to
### templatefile, which reads only `${` and `%{`, and are resolved by Nomad's
### own template engine against the secret variables openviking.hcl binds.
###
### Only values Terraform discovers at plan time are substituted. Every static
### address stays in the document, where check_openviking_config.py can assert
### it; a token there would hide the setting the check exists for.
locals {
  openviking_ov_conf = jsonencode(jsondecode(templatefile(
    "${path.module}/services/openviking/ov.conf.json",
    {
      s3_endpoint   = "http://${data.consul_service.seaweedfs.service[0].node_address}:8333"
      postgres_host = data.consul_service.postgres.service[0].node_address
    }
  )))
}

### OpenViking — context store for agents, on radxa beside Bifrost.
###
### The image is DERIVED: the upstream one carries neither ov-postgres nor
### psycopg, and storage.vectordb.backend names a dotted import path that
### OpenViking resolves at startup, so against the upstream image the backend
### does not exist. Both tags are pinned HERE and read by
### services/openviking/justfile, so what is built and what is deployed cannot
### drift. `:latest` is not a pin: it moves with every upstream release.
###
### Built and pushed by hand; see services/openviking/README.md.
resource "nomad_job" "openviking" {
  # Registration is not readiness: the default (detach = true) returns as
  # soon as Nomad accepts the job. The provisioner below polls /ready too,
  # but this stops the apply racing ahead of the deployment.
  detach = false

  jobspec = templatefile(
    "${path.module}/services/openviking.hcl",
    {
      openviking_hostname = "radxa-dragon-q6a"
      openviking_host     = "192.168.2.50"

      openviking_base_image = "ghcr.io/volcengine/openviking:v0.5.6"
      openviking_image      = "ghcr.io/jasperhg90/openviking:v0.5.6-1"

      # The config document, already parsed, substituted and re-encoded. Every
      # host and endpoint it needs is baked in above, so the jobspec takes none
      # of them separately.
      ov_conf = local.openviking_ov_conf

      # Reflection's delta store. Same Consul lookup the ov.conf local does,
      # because ov-ext opens its own pool rather than borrowing the backend's.
      postgres_host = data.consul_service.postgres.service[0].node_address

      openviking_db_secret      = vault_kv_secret_v2.openviking_db_credentials.path
      openviking_s3_secret      = vault_kv_secret_v2.seaweedfs_credentials["openviking"].path
      openviking_bifrost_secret = vault_kv_secret_v2.bifrost_openviking_key.path

      # The root key. It authenticates ROOT for account and user management;
      # humans use their own per-user keys (secrets.tf).
      openviking_root_key_secret = vault_kv_secret_v2.openviking_root_key.path
    }
  )

  # The database must exist before the adapter creates its tables, and the
  # Bifrost key before the config template renders. No role dependency: this
  # job authenticates to SeaweedFS with a static key (see secrets.tf). The
  # bucket and the key's policy must exist before the first boot writes to
  # the bucket. Moving the policy to a new bucket replaces it, and the key's
  # secret does not change, so nothing else orders the job after it.
  depends_on = [
    postgresql_database.database,
    vault_kv_secret_v2.bifrost_openviking_key,
    aws_s3_bucket.seaweedfs,
    aws_iam_user_policy.seaweedfs,
  ]
}

### Copies the trees the operator kept from the old OpenViking bucket into
### openviking-v2, on dispatch. Remove it, with its key in storage.tf and
### secrets.tf, once the operator signs off on the carry-over.
resource "nomad_job" "ov_carry_over" {
  jobspec = templatefile(
    "${path.module}/services/ov-carry-over.hcl",
    {
      seaweedfs_secret = vault_kv_secret_v2.ov_carry_over_seaweedfs_credentials.path
      seaweedfs_host   = data.consul_service.seaweedfs.service[0].node_address
    }
  )

  depends_on = [aws_iam_user_policy.seaweedfs_carry_over]
}

### ov-dash — the browser face of OpenViking, on the node phoenix vacated.
###
### `openviking.lab.orangecluster.nl`, not a new name. That hostname used to
### reach OpenViking itself through an oauth2-proxy on 4182; the proxy is gone,
### the API answers on `openviking-api.lab` instead, and the shorter name is
### what a person now types. HAProxy's own comment in
### infrastructure/services/haproxy.hcl records the handover.
###
### SIGN-IN IS A THREE-HOP CHAIN, and every hop is here or in the
### infrastructure root:
###
###   1. The browser goes to Vault's `lab` provider and comes back to
###      /auth/callback with an ID token. The second factor is asked there, at
###      Vault's own page (infrastructure/identity.tf).
###   2. ov-dash trades that token for a Vault token on the `jwt-lab` mount,
###      which resolves to the person's entity through an alias.
###   3. It mints `identity/oidc/token/openviking` as them and revokes the
###      login token. That minted token is what every later request carries.
###
### Hop 3 is why this is not the plain `vault-oidc` mode: OpenViking pins one
### issuer and one audience (services/openviking/ov.conf.json), and a provider
### ID token carries neither, so the trade is what leaves ov-dash holding a
### credential the API already accepts.
###
### `vault_oidc_role` is the literal "openviking", not a reference: the role is
### `vault_identity_oidc_role.openviking` in the INFRASTRUCTURE root, and the two
### roots are linked by static name rather than remote state, the same way the
### memex OIDC client is read above. That role templates `ov_account` and
### `ov_user` from the signing entity's metadata, which is the identity
### OpenViking answers as -- and the token is minted with the PERSON's Vault
### token, so this job needs no grant on that path. `vault_jwt_mount`,
### `vault_jwt_role` and the KV path under `ov_dash_oidc_client` are linked the
### same way.
###
### `vault_addr` is the edge hostname rather than 192.168.2.30:8200. The token
### exchange and the mint both carry credentials, so they go over TLS even
### in-cluster; every other address here is plaintext because none of them
### carries one.
###
### 0.5.0 is the release that carries hop 2: it trades the ID token at
### `auth/jwt-lab/login` and mints from `identity/oidc/token/openviking`
### itself, which is why the env below is `vault-oidc`. 0.4.0 read that mode
### but handed the ID token straight to OpenViking, and 0.3.0 did not know it.
###
### APPLY ORDER STILL MATTERS: the Vault chain in the infrastructure root has
### to exist first, or this job boots with an empty OIDC_CLIENT_ID and no
### sign-in completes. docs/how-to/roll-out-vault-login-mfa.md, steps 3 and 4.
resource "nomad_job" "ov_dash" {
  jobspec = templatefile(
    "${path.module}/services/ov-dash.hcl",
    {
      ov_dash_hostname = "orangepi4a"
      ov_dash_host     = "192.168.2.29"

      # Built and released from JasperHG90/openviking_extensions: Actions ->
      # release, package ov-dash. Pinned rather than `latest`, which that
      # workflow moves on every release. arm64 confirmed in the manifest list.
      ov_dash_image = "ghcr.io/jasperhg90/ov-dash:0.7.0"

      ov_dash_public_origin  = "https://openviking.lab.orangecluster.nl"
      ov_dash_session_secret = vault_kv_secret_v2.ov_dash_config.path
      ov_dash_oidc_client    = "${var.secret_mount}/data/default/ov-dash/oidc"

      openviking_host   = "192.168.2.50"
      vault_addr        = "https://vault.lab.orangecluster.nl"
      vault_oidc_issuer = local.vault_oidc_issuer
      vault_oidc_role   = "openviking"
      vault_jwt_mount   = "jwt-lab"
      vault_jwt_role    = "ov-dash"
    }
  )

  ### APPLY THIS IN TWO STEPS, phoenix first. Terraform draws no edge between
  ### a removed resource's destroy and an unrelated create, so this job can
  ### register while phoenix still holds 2000 CPU and 1024 MB on the same node.
  ### orangepi4a had 72 MB free before phoenix left, so the alloc does not fit
  ### and Nomad parks a blocked evaluation until phoenix's is reaped. It
  ### self-heals, but `terraform apply` reports a registered job with an
  ### unplaced alloc, which reads exactly like a broken deploy.
  depends_on = [vault_kv_secret_v2.ov_dash_config]
}

### ov-sync-consumer: applies filer events on the ov-sync bucket to
### OpenViking. The receiver half runs inside the seaweedfs job in the
### infrastructure root and publishes to NATS; this half reads the stream on
### radxa beside NATS and OpenViking. It listens on no port, so it needs no
### firewall rule.
###
### Its OpenViking identity (lab/jasper) is the `ov-sync-consumer` entry in
### the infrastructure root's var.vault_openviking_workloads, and its bucket
### role is its entry in local.seaweedfs_keyless_jobs there. Apply that root
### first.
resource "nomad_job" "ov_sync_consumer" {
  jobspec = templatefile(
    "${path.module}/services/ov-sync-consumer.hcl",
    {
      # applications/ov-sync-consumer/justfile builds and pushes THIS tag,
      # and refuses when the infrastructure root's line differs.
      ov_sync_consumer_image = "ghcr.io/jasperhg90/ov-sync-consumer:v0.1.1"

      s3_host         = data.consul_service.seaweedfs.service[0].node_address
      openviking_host = "192.168.2.50"
      nats_url        = "nats://192.168.2.50:4222"

      # Bucket prefix <owner>/<repo>/ to the OpenViking folder its files land
      # in. A prefix not listed here is skipped.
      prefixes = jsonencode({
        "JasperHG90/localstack/"               = "viking://user/jasper/resources/projects/localstack/"
        "JasperHG90/loop-engineering-harness/" = "viking://user/jasper/resources/projects/loop-engineering-harness/"
        # The operator's local ovsq folders, each under its own subdir. Never
        # map a folder that holds another: catch-up deletes what it lacks.
        "JasperHG90/local/" = "viking://user/jasper/resources/local/"
      })
    }
  )
}

### driftwatch — the daily canary over the two retrieval models.
###
### The goldset is round-tripped through jsondecode/jsonencode line by line,
### the same shape dash's tiles.json and memex's auth_keys.json already use:
### a malformed row fails `terraform plan` rather than reaching the job and
### crashing it on startup. jsonencode also guarantees one compact line per
### row, which is what the JSONL reader on the other side expects however the
### source file happens to be wrapped.
locals {
  driftwatch_goldset = join(
    "\n",
    [
      for line in split("\n", trimspace(file("${path.module}/services/driftwatch/goldset.jsonl"))) :
      jsonencode(jsondecode(line))
    ]
  )

  ### The rerank set, same treatment. Its rows carry a `candidates` array, so
  ### a malformed one is a plan-time failure here rather than a job that
  ### starts and scores nothing.
  driftwatch_rerank_goldset = join(
    "\n",
    [
      for line in split("\n", trimspace(file("${path.module}/services/driftwatch/rerank-goldset.jsonl"))) :
      jsonencode(jsondecode(line))
    ]
  )
}

resource "nomad_job" "driftwatch" {
  jobspec = templatefile(
    "${path.module}/services/driftwatch.hcl",
    {
      # radxa, not the Jetson. embark's firewall entry already admits this
      # address on port 8000, and the canary stays off the node it measures.
      driftwatch_hostname = "radxa-dragon-q6a"
      driftwatch_host     = "192.168.2.50"

      # Built and pushed by hand; see services/driftwatch/README.md. The
      # justfile beside it reads THIS line, so what is built and what is
      # deployed cannot drift.
      driftwatch_image = "ghcr.io/jasperhg90/driftwatch:v0.1.0"

      # embark's own port, not the Bifrost gateway. See the header of
      # services/driftwatch.hcl for why.
      embark_url = "http://192.168.2.46:8000"

      # The names embark itself serves, which are the keys of
      # services/embark/models.json. NOT the `embark/embedding` form, which is
      # Bifrost's provider-prefixed alias and means nothing to embark.
      embedding_model = "embedding"
      rerank_model    = "reranker"

      embark_key_secret = vault_kv_secret_v2.driftwatch_embark_key.path
      goldset           = local.driftwatch_goldset
      rerank_goldset    = local.driftwatch_rerank_goldset
    }
  )

  depends_on = [
    nomad_job.embark,
    vault_kv_secret_v2.driftwatch_embark_key,
  ]
}

### NO ACCOUNT PROVISIONER HERE, AND THAT IS NOT AN OVERSIGHT.
###
### This root used to carry a `null_resource.openviking_users` that POSTed one
### account per person to /api/v1/admin/accounts with the root key. Under
### `auth_mode: "oidc"` that call cannot authenticate at all: the OIDC plugin
### never consults `server.root_api_key`, and it resolves every caller to role
### USER, so no admin route has a reachable credential.
###
### Leaving it in place would have failed the apply rather than been inert. Its
### trigger hashed the jobspec, the jobspec carries ov.conf.json, so flipping
### the auth mode re-ran it, and its guarded curl exits 1 on anything but
### 200/201/409.
###
### No account needs creating first. The OIDC plugin creates nothing, and on
### an empty bucket a token for lab/jasper listed, wrote, read and searched on
### the first try (spike:ov-fresh-instance/3), which is how openviking-v2
### started. `scripts/ov_identity_probe.py` checks who a token resolves to.

### Dash — the cluster landing page (L3), split into a frontend and a
### backend task in the same job (L4). The tile list lives in
### services/dash/tiles.json, round-tripped through jsondecode/jsonencode
### so a syntax error fails `terraform plan` rather than reaching the job,
### the same pattern memex's auth_keys.json/auth_oidc.json already use
### (see this file's `locals.memex_auth_keys` comment). Still feeds the
### backend task only -- the frontend has no separate tile-metadata source
### (L4 P15).
locals {
  dash_tiles_json = jsonencode(jsondecode(file("${path.module}/services/dash/tiles.json")))
}

resource "nomad_job" "dash" {
  jobspec = templatefile(
    "${path.module}/services/dash.hcl",
    {
      # Two images, one per task (L4's frontend/backend split) — pinned
      # independently since the two build contexts are now separate
      # directories with no shared version.
      dash_frontend_version = "0.3.0"
      dash_backend_version  = "0.3.0"
      # Direct IP, not the `dash.lab.orangecluster.nl` edge hostname: this
      # is an internal, server-side read of Nomad's/Consul's own API, the
      # same convention prometheus.hcl's `consul_address` var already uses
      # (infrastructure/services.tf's prometheus resource) rather than the
      # devcontainer-only `localstack.local` convenience hostname.
      nomad_addr  = "http://192.168.2.30:4646"
      consul_addr = "http://192.168.2.30:8500"
      tiles_json  = local.dash_tiles_json
    }
  )
}

### registry-ui — what the cluster registry holds: KitOps ModelKits with
### their own model cards, and container images. Same two-task split dash
### uses (a static frontend, a backend that does the reading), and its own
### job so neither service can take the other down.
resource "nomad_job" "registry_ui" {
  jobspec = templatefile(
    "${path.module}/services/registry-ui.hcl",
    {
      registry_ui_frontend_version = "0.1.0"
      registry_ui_backend_version  = "0.1.0"

      # The edge hostname, not the registry's own port: that port admits
      # HAProxy's node alone (local.firewall_rules above), and TLS
      # terminates at the edge.
      registry_addr        = "https://${local.embark_registry}"
      registry_auth_secret = vault_kv_secret_v2.registry_ui_credentials.path
    }
  )
}

### Memex's auth config lives in services/memex/*.json, not inline in the job
### template (mirrors the services/hermes/ subfolder pattern), so changing a
### key or a grant is a plain-JSON edit. Both locals round-trip their file
### through jsondecode/jsonencode: that catches a syntax error in the JSON at
### plan time instead of handing memex broken config, and jsonencode always
### emits compact single-line output, which the surrounding KEY='...' env
### line requires regardless of how the source file is formatted. One side
### effect: jsonencode sorts object keys, so the rendered JSON's key order
### no longer matches either source file byte-for-byte — only array order
### (grant_rules, providers) is preserved and load-bearing.
###
### auth_keys.json needs no substitution: every `{{ .Data.data.* }}` entry is
### a Nomad/Consul-template placeholder, opaque to Terraform, resolved by
### Nomad's own template engine inside memex.hcl's `with secret` scope.
###
### auth_oidc.json carries `{{...}}` placeholders for the three values only
### Terraform knows (both issuer URLs, the human client_id); `lookup(...,
### token, token)` substitutes a known placeholder and passes any other
### string through unchanged (e.g. the literal `"memex"` audience).
### Substitution only runs over `issuer` and `audience` — a `{{...}}` token
### anywhere else in the file (e.g. a grant_rule `value`) passes through
### unchanged and would reach Nomad's own `{{ }}` template engine unresolved.
###
### Within each OIDC provider's grant_rules, ORDER IS LOAD-BEARING: memex
### takes the first matching rule and stops. The Vault provider's admin
### group must stay listed before its reader group, or a dual-tier human
### silently downgrades. See the V5 check (step 14) in
### docs/how-to/verify-memex-oidc.md.
### Both `value`s there are Vault GROUP NAMES, spelled exactly as the keys in
### `local.app_user_groups` in the OTHER Terraform root
### (deployments/infrastructure/identity.tf) — Terraform cannot enforce that
### coupling across roots.
###
### hermes holds `admin`, unscoped, deliberately: the win R5 shipped was no
### long-lived secret on the host, NOT less privilege, and narrowing it to
### writer + vault_ids was left as an explicit follow-up
### (.loop/archive/R5-rollout-memex-oidc-auth/plan.md, Q3).
locals {
  memex_auth_keys = jsonencode(jsondecode(file("${path.module}/services/memex/auth_keys.json")))

  memex_auth_oidc_substitutions = {
    "{{nomad_oidc_issuer}}"    = local.nomad_oidc_issuer
    "{{vault_oidc_issuer}}"    = local.vault_oidc_issuer
    "{{memex_oidc_client_id}}" = data.vault_identity_oidc_client_creds.memex.client_id
  }

  memex_auth_oidc = jsonencode([
    for provider in jsondecode(file("${path.module}/services/memex/auth_oidc.json")) : merge(
      provider,
      {
        issuer   = lookup(local.memex_auth_oidc_substitutions, provider.issuer, provider.issuer)
        audience = [for a in provider.audience : lookup(local.memex_auth_oidc_substitutions, a, a)]
      }
    )
  ])
}

### No-op output whose only job is a plan-time guard on auth_oidc.json's
### grant_rule field names. memex's own OidcGrantRule model ignores unknown
### keys (pydantic's extra='ignore' default) rather than rejecting them, and
### a rule with no vault_ids is unrestricted — so a typo like "vault_id"
### for "vault_ids" is silently dropped server-side and silently widens that
### grant to every vault. Terraform can't see memex's schema, but it can
### refuse to plan a key name outside it.
output "memex_auth_oidc_shape_check" {
  value       = null
  description = "No-op: exists to carry the precondition below."
  precondition {
    condition = alltrue([
      for provider in jsondecode(local.memex_auth_oidc) : alltrue([
        for rule in provider.grant_rules :
        length(setsubtract(keys(rule), ["claim", "value", "policy", "vault_ids", "read_vault_ids"])) == 0
      ])
    ])
    error_message = "A grant_rule in services/memex/auth_oidc.json has a key outside memex's OidcGrantRule schema (claim, value, policy, vault_ids, read_vault_ids). memex ignores unknown keys rather than rejecting them, so this is very likely a typo that would silently change the grant's scope — fix the field name."
  }
}

### Memex
###
### Staged, not dead. Commented out to free jetson-orin-nano for embark, which
### needs the GPU there and will not fit beside memex's ~6.5 GB. Uncomment when
### memex has somewhere else to run: change `memex_host` to that node first, or
### it lands back on the Jetson and one of the two stops placing. It also needs
### an object store first: its old bucket was not carried over to SeaweedFS,
### so add a `memex` entry to `local.buckets` (storage.tf) and its key to
### secrets.tf, then pass that key's path as `memex_s3_secret`. Its edge
### route, alert and dashboard rows were removed while it is staged: put back
### the `memex` acl, use_backend and backend in
### infrastructure/services/haproxy.hcl, the MemexLogErrorBurst rule in
### grafana/alert-rules.yaml, the Memex row in grafana/services.json, and a
### `local.firewall_rules` entry admitting HAProxy (192.168.2.30) to its port.
# resource "nomad_job" "memex" {
#   jobspec = templatefile(
#     "${path.module}/services/memex.hcl",
#     {
#       memex_postgres_secret = vault_kv_secret_v2.memex_db_credentials.path
#       memex_s3_secret       = <a SeaweedFS key for memex; see below>
#       memex_auth_secret     = vault_kv_secret_v2.memex_auth_keys.path
#       postgres_host         = data.consul_service.postgres.service[0].node_address
#       s3_host               = data.consul_service.seaweedfs.service[0].node_address
#       memex_host            = "192.168.2.46"
#       memex_auth_keys       = local.memex_auth_keys
#       memex_auth_oidc       = local.memex_auth_oidc
#       bifrost_host          = "192.168.2.50"
#       memex_version         = "1.2.0"
#       # Bifrost virtual key issued to Memex (default/memex/bifrost). Memex's
#       # default/extraction/reflection models all call Bifrost /v1 with this key.
#       bifrost_key_secret = vault_kv_secret_v2.bifrost_memex_key.path
#     }
#   )
#   # Deploy Memex only after its Bifrost key exists in Vault.
#   depends_on = [postgresql_database.database, vault_kv_secret_v2.bifrost_memex_key]
# }

### Bifrost — LLM gateway: load-balances two Ollama Cloud keys, falls back to Gemini (ADR-001)
resource "nomad_job" "bifrost" {
  # Registration is not readiness: the default (detach = true) returns as
  # soon as Nomad accepts the job, so null_resource.bifrost_ready could poll
  # the old allocation before it stopped.
  detach = false

  jobspec = templatefile(
    "${path.module}/services/bifrost.hcl",
    {
      bifrost_hostname = "radxa-dragon-q6a"
      bifrost_host     = "192.168.2.50"
      bifrost_version  = "2.7.0"
      # Externally seeded in Vault (not Terraform-managed):
      #   vault kv put secret/default/bifrost/ollama-personal API_KEY=...
      #   vault kv put secret/default/bifrost/ollama-work    API_KEY=...
      #   vault kv put secret/default/bifrost/gemini          GOOGLE_API_KEY=...
      #   vault kv put secret/default/bifrost/credentials username=... password=...
      #   vault kv put secret/default/bifrost/typesafe        TYPESAFE_API_KEY=...
      ollama_personal_secret     = "${var.secret_mount}/data/default/bifrost/ollama-personal"
      ollama_work_secret        = "${var.secret_mount}/data/default/bifrost/ollama-work"
      gemini_secret              = "${var.secret_mount}/data/default/bifrost/gemini"
      bifrost_credentials_secret = "${var.secret_mount}/data/default/bifrost/credentials"
      typesafe_secret            = "${var.secret_mount}/data/default/bifrost/typesafe"
      # config_store is Postgres (see bifrost.hcl); the bifrost role/DB are
      # provisioned in database.tf and the creds stored at default/bifrost/db.
      bifrost_postgres_host = data.consul_service.postgres.service[0].node_address
      bifrost_db_secret     = vault_kv_secret_v2.bifrost_db_credentials.path
      # embark as a custom OpenAI-compatible provider, reached as
      # "embark/embedding". Not user-facing: embark's firewall admits cluster
      # nodes only, so Bifrost is how anything gets embeddings.
      embark_host       = "192.168.2.46"
      embark_key_secret = vault_kv_secret_v2.bifrost_embark_key.path
    }
  )
  # Bifrost migrates its config_store schema on startup, so the DB must exist
  # first. The embark key must exist before the provider template renders.
  depends_on = [postgresql_database.database, vault_kv_secret_v2.bifrost_embark_key]
}

# Admin creds the bifrost provider authenticates with and Bifrost itself reads
# via env.BIFROST_ADMIN_USERNAME/PASSWORD. Externally seeded (see comment above).
ephemeral "vault_kv_secret_v2" "bifrost_admin" {
  mount = var.secret_mount
  name  = "default/bifrost/credentials"
}

# The bifrost terraform provider has no retry/wait, so a virtual_key create can
# 401/refuse against a not-yet-ready Bifrost. This gate polls /health (always
# whitelisted, even with auth enabled) until the gateway is up before the key
# resource runs.
resource "null_resource" "bifrost_ready" {
  depends_on = [nomad_job.bifrost]

  # Carry the endpoint and a hash of the jobspec. The jobspec hash forces this
  # gate to replace (and re-poll /health) on every Bifrost redeploy, so virtual
  # keys (which depend on this resource) are only touched after the gateway is
  # back up. Carrying the endpoint in triggers also makes the bifrost provider
  # (providers.tf) depend on this resource: the provider cannot configure until
  # Bifrost is up, instead of racing a restart against a hardcoded IP.
  triggers = {
    endpoint = "http://192.168.2.50:8080"
    jobspec  = sha1(nomad_job.bifrost.jobspec)
  }

  provisioner "local-exec" {
    interpreter = ["/bin/sh", "-c"]
    command     = <<-EOT
      for i in $(seq 1 60); do
        if curl -fsS ${self.triggers.endpoint}/health >/dev/null 2>&1; then
          echo "bifrost ready"
          exit 0
        fi
        echo "waiting for bifrost /health..."
        sleep 2
      done
      echo "bifrost did not become ready" >&2
      exit 1
    EOT
  }
}

# Hermes virtual key: allow-all on ollama + gemini + embark. allowed_models=["*"] is the
# wildcard (Bifrost IsUnrestricted); key_ids=["*"] allows all upstream keys.
# Note: the wildcard does NOT bypass Bifrost's model catalog — a requested model
# must still exist in the catalog for the provider (plugins/governance/resolver.go
# IsModelAllowedForProvider). ollama models not in the catalog 403 as
# "Model not allowed for this virtual key" regardless of this allowlist.
# NOTE: keep provider_configs in ALPHABETICAL order by `provider`. The Bifrost
# API returns this list sorted, but the Terraform provider models it as an
# ordered list, so any other order fails the post-apply consistency check with
# "produced an unexpected new value: .provider_configs[N].provider" -- the
# write lands, the plan errors. Adding "embark" after "ollama"/"gemini" is what
# first hit it.
resource "bifrost_virtual_key" "hermes" {
  name = "hermes"

  provider_configs = [
    { provider = "embark", allowed_models = ["*"], key_ids = ["*"], weight = 1 },
    { provider = "gemini", allowed_models = ["*"], key_ids = ["*"], weight = 1 },
    { provider = "ollama", allowed_models = ["*"], key_ids = ["*"], weight = 1 }
  ]

  depends_on = [null_resource.bifrost_ready]
}

# Memex virtual key: allow-all on ollama + gemini + embark. Same wildcard
# semantics as the Hermes key: allowed_models=["*"], key_ids=["*"]. See the
# Hermes comment for the model-catalog caveat.
resource "bifrost_virtual_key" "memex" {
  name = "memex"

  provider_configs = [
    { provider = "embark", allowed_models = ["*"], key_ids = ["*"], weight = 1 },
    { provider = "gemini", allowed_models = ["*"], key_ids = ["*"], weight = 1 },
    { provider = "ollama", allowed_models = ["*"], key_ids = ["*"], weight = 1 }
  ]

  depends_on = [null_resource.bifrost_ready]
}

# OpenViking virtual key.
# embark carries embedding and rerank; ollama carries the VLM that writes image
# summaries. Alphabetical by `provider` -- see the Hermes key's comment for why
# any other order fails the post-apply consistency check.
#
# `allowed_models = ["*"]` does NOT bypass Bifrost's model catalog. Only
# glm-5.3-flash was measured to accept an image: plain glm-5.3, glm-5.2,
# glm-5.1 and both deepseek-v4 variants are in the catalog and answer text
# while refusing image input with "this model does not support image input".
resource "bifrost_virtual_key" "openviking" {
  name = "openviking"

  provider_configs = [
    { provider = "embark", allowed_models = ["*"], key_ids = ["*"], weight = 1 },
    { provider = "gemini", allowed_models = ["*"], key_ids = ["*"], weight = 1 },
    { provider = "ollama", allowed_models = ["*"], key_ids = ["*"], weight = 1 }
  ]

  depends_on = [null_resource.bifrost_ready]
}

# Router virtual key: its chats go through the Complexity Router in bifrost.hcl,
# which asks ollama/clef:27b how hard each prompt is and reroutes it to the tier
# model. Every other key matches the passthrough rule (priority 10) before any
# tier rule, so it keeps its model and pays no classifier call. Alphabetical by
# `provider` -- see the Hermes key's comment.
#
# ollama names its four models instead of "*": the wildcard only admits catalog
# models, and a model outside the catalog 403s as model_blocked
# (spike:bifrost-decision-router/5). No consumer yet, so the key's value is read
# from the admin UI and not written to Vault.
resource "bifrost_virtual_key" "router" {
  name = "router"

  provider_configs = [
    { provider = "ollama", allowed_models = ["clef:27b", "deepseek-v4.1-flash", "gpt-oss:120b", "mistral-large-4"], key_ids = ["*"], weight = 1 },
    { provider = "typesafe", allowed_models = ["*"], key_ids = ["*"], weight = 1 }
  ]

  depends_on = [null_resource.bifrost_ready]
}

# kmctl CI virtual key: kmctl's knowledge audit (JasperHG90/kmctl) calls these
# three models through the edge, over a tailnet-only lab-auth join (ADR 0035).
# The key sits in kmctl's AUDIT_API_KEY GitHub secret, not in Vault, so it
# names its models instead of "*" and a leaked copy reaches only these. Read
# its value from the admin UI. All three were measured in Bifrost's catalog
# (spike:kmctl-ci-bifrost/1); a name outside it is refused whatever this says.
resource "bifrost_virtual_key" "kmctl_ci" {
  name = "kmctl-ci"

  provider_configs = [
    { provider = "ollama", allowed_models = ["deepseek-v4.1-flash", "gemma4:31b", "inkling-2-small"], key_ids = ["*"], weight = 1 }
  ]

  depends_on = [null_resource.bifrost_ready]
}
