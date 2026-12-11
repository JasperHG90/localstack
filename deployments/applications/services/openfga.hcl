### OpenFGA: the authorization server OpenObserve Enterprise checks every role
### against. With O2_OPENFGA_ENABLED and no OpenFGA answering, OpenObserve
### panics at start, so nomad_job.openobserve depends on this job.
###
### Same node as OpenObserve, host networking, every listener on 127.0.0.1:
### nothing off the node can reach it, so it needs no firewall rule. It still
### takes a preshared key, because OpenObserve's webhooks can reach loopback.
### OpenFGA binds all addresses by default, and the playground (3000) is off.
###
### Postgres, not memory: memory storage drops every role binding on restart.
### OpenObserve reuses its store and model across restarts of either side
### (spike:openobserve-enterprise/6).
job "openfga" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "openfga" {
    count = 1

    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "orangepi4a"
    }

    # Declared so Nomad hands these ports to no other job on the node.
    network {
      port "http" {
        static = 8080
      }
      port "grpc" {
        static = 8081
      }
      port "metrics" {
        static = 2112
      }
    }

    task "migrate" {
      driver = "podman"

      lifecycle {
        hook    = "prestart"
        sidecar = false
      }

      vault {}

      template {
        data        = <<-EOH
        OPENFGA_DATASTORE_ENGINE=postgres
        {{- with secret "${db_secret}" }}
        OPENFGA_DATASTORE_URI=postgres://{{ .Data.data.username }}:{{ .Data.data.password }}@${postgres_host}:5432/openfga?sslmode=disable
        {{- end }}
        EOH
        destination = "secrets/db.env"
        env         = true
      }

      config {
        ### Pinned by digest ALONE (tag v1.23.0). A reference carrying both a
        ### tag and a digest is rejected by the podman driver at run time.
        image        = "docker.io/openfga/openfga@sha256:2a1b4ef95f2f27e6d420f11cf14390b4f537e699de8d18b6a07d8b355e11cf02"
        args         = ["migrate"]
        network_mode = "host"
      }

      resources {
        cpu    = 100
        memory = 128
      }
    }

    task "openfga" {
      driver = "podman"

      vault {}

      env {
        OPENFGA_HTTP_ADDR          = "127.0.0.1:8080"
        OPENFGA_GRPC_ADDR          = "127.0.0.1:8081"
        OPENFGA_METRICS_ADDR       = "127.0.0.1:2112"
        OPENFGA_PLAYGROUND_ENABLED = "false"
        OPENFGA_AUTHN_METHOD       = "preshared"
      }

      ### OpenObserve allows loopback URLs for its model provider, so its users
      ### could point a webhook here; the key keeps them out. /healthz needs no
      ### key, so the check below still passes (spike:openobserve-model-provider/3).
      template {
        data        = <<-EOH
        OPENFGA_AUTHN_PRESHARED_KEYS={{ with secret "${fga_key_secret}" }}{{ .Data.data.key }}{{ end }}
        EOH
        destination = "secrets/authn.env"
        env         = true
      }

      template {
        data        = <<-EOH
        OPENFGA_DATASTORE_ENGINE=postgres
        {{- with secret "${db_secret}" }}
        OPENFGA_DATASTORE_URI=postgres://{{ .Data.data.username }}:{{ .Data.data.password }}@${postgres_host}:5432/openfga?sslmode=disable
        {{- end }}
        EOH
        destination = "secrets/db.env"
        env         = true
      }

      ### The check runs from the Consul agent on this node, so it can reach
      ### the loopback listener; the node's LAN address would be refused.
      service {
        name    = "openfga"
        port    = "http"
        address = "127.0.0.1"

        check {
          name     = "openfga health"
          type     = "http"
          path     = "/healthz"
          interval = "15s"
          timeout  = "3s"
        }
      }

      config {
        ### Pinned by digest ALONE (tag v1.23.0). A reference carrying both a
        ### tag and a digest is rejected by the podman driver at run time.
        image        = "docker.io/openfga/openfga@sha256:2a1b4ef95f2f27e6d420f11cf14390b4f537e699de8d18b6a07d8b355e11cf02"
        args         = ["run"]
        ports        = ["http", "grpc", "metrics"]
        network_mode = "host"
      }

      ### Not yet measured on the node; .okf/components/openobserve.md records
      ### the figure after the first apply.
      resources {
        cpu    = 200
        memory = 192
      }
    }
  }
}
