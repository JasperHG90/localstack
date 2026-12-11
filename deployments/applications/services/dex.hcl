### Dex: the OIDC bridge between Vault and OpenObserve. OpenObserve's only SSO
### is O2_DEX_*, and it reads the access token as a JWT, which Vault's opaque
### `hvb.` token is not (spike:openobserve-enterprise/3 and 4). Dex signs
### people in through Vault's `lab` provider and hands OpenObserve JWTs.
###
### On ubuntu, not beside OpenObserve: orangepi4a had about 8 MB unallocated
### (loop ticket openobserve-dex-signin). Dex keeps no local state, and every
### caller reaches it through the edge at dex.lab.orangecluster.nl, so the
### firewall admits HAProxy's node alone.
###
### Postgres, not memory: memory storage makes a new signing key on every
### restart, and OpenObserve caches Dex's keys for up to six hours without
### refetching on an unknown key (spike:openobserve-enterprise/11).
job "dex" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "dex" {
    count = 1

    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "ubuntu"
    }

    network {
      port "http" {
        static = 5556
      }
      port "telemetry" {
        static = 5558
      }
    }

    task "dex" {
      driver = "podman"

      vault {}

      ### config.yaml holds no secret: Dex expands $DEX_* in its storage and
      ### connector config, and reads the static client's secret from
      ### secretEnv.
      template {
        data        = <<-EOH
        {{- with secret "${db_secret}" }}
        DEX_DB_USER={{ .Data.data.username }}
        DEX_DB_PASSWORD={{ .Data.data.password }}
        {{- end }}
        {{- with secret "${vault_client_secret}" }}
        DEX_VAULT_CLIENT_ID={{ .Data.data.client_id }}
        DEX_VAULT_CLIENT_SECRET={{ .Data.data.client_secret }}
        {{- end }}
        {{- with secret "${openobserve_client_secret}" }}
        DEX_OPENOBSERVE_CLIENT_SECRET={{ .Data.data.secret }}
        {{- end }}
        EOH
        destination = "secrets/dex.env"
        env         = true
      }

      template {
        data        = <<-EOF
${config_yaml}
        EOF
        destination = "local/config.yaml"
        change_mode = "restart"
      }

      ### The check runs from the Consul agent on this node, so it reaches the
      ### telemetry listener on loopback. /healthz/ready also checks storage.
      service {
        name    = "dex"
        port    = "telemetry"
        address = "127.0.0.1"
        tags    = ["http", "auth"]

        check {
          name     = "dex ready"
          type     = "http"
          path     = "/healthz/ready"
          interval = "15s"
          timeout  = "3s"
        }
      }

      config {
        ### Pinned by digest ALONE (tag v2.44.0). A reference carrying both a
        ### tag and a digest is rejected by the podman driver at run time.
        image        = "ghcr.io/dexidp/dex@sha256:5d0656fce7d453c0e3b2706abf40c0d0ce5b371fb0b73b3cf714d05f35fa5f86"
        args         = ["dex", "serve", "/local/config.yaml"]
        ports        = ["http", "telemetry"]
        network_mode = "host"
      }

      ### Dex peaked at 35 MB resident through sign-ins and restarts
      ### (spike:openobserve-enterprise/11).
      resources {
        cpu    = 100
        memory = 64
      }
    }
  }
}
