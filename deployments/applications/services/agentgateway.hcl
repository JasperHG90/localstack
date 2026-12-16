### agentgateway: the LLM gateway. One port serves the model API and the UI, and
### callers reach it through HAProxy at agentgateway.lab.orangecluster.nl. They
### present a Vault identity token or a virtual key; people sign in to the UI
### through Vault.
###
### model_sync.py writes the config agentgateway runs: `models` once before the
### gateway starts, `model-sync` once a day after. agentgateway reloads it
### without a restart.
job "agentgateway" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "agentgateway" {
    count = 1

    ### The Jetson is kept for embark.
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "radxa-dragon-q6a"
    }

    ### Keeps /alloc/data, and so the last model lists, for the next allocation.
    ephemeral_disk {
      sticky = true
    }

    ### The gateway ends when Vault's signing keys cannot be read at start.
    ### `delay` keeps trying, where the default gives up on the allocation.
    restart {
      attempts = 5
      interval = "5m"
      delay    = "20s"
      mode     = "delay"
    }

    network {
      port "http" {
        static = 8090
      }
      port "metrics" {
        static = 8091
      }
      port "ready" {
        static = 8092
      }
    }

    task "agentgateway" {
      driver = "podman"

      vault {
        role = "${vault_role}"
      }

      service {
        name    = "agentgateway"
        port    = "http"
        address = "${host}"
        tags    = ["http", "llm", "gateway"]

        check {
          type     = "http"
          port     = "ready"
          path     = "/healthz/ready"
          interval = "30s"
          timeout  = "3s"
        }
      }

      config {
        image        = "cr.agentgateway.dev/agentgateway:v${version}"
        args         = ["-f", "/alloc/data/gateway.json"]
        network_mode = "host"
      }

      template {
        data        = <<EOF
${secrets_env}
{{- with secret "${db_secret}" }}
DATABASE_URL=postgres://{{ .Data.username }}:{{ .Data.password }}@${postgres_host}:5432/agentgateway
{{- end }}
EOF
        destination = "secrets/agentgateway.env"
        env         = true
      }

      ### A span carries the whole prompt. At the default of 512 spans a batch,
      ### 6 parallel calls of 2 MB ran out of 512 MB. One at a time also stays
      ### under Alloy's 4 MB message limit.
      env {
        OTEL_BSP_MAX_EXPORT_BATCH_SIZE = "1"
        OTEL_BSP_MAX_QUEUE_SIZE        = "64"
      }

      ### Memory follows body size times parallel calls: 21 MiB idle, about 220
      ### after 200 calls of 3 MB, 6 at a time, and killed at 12 parallel calls
      ### of 4 MB. The busiest moment in a week was 6 calls at once.
      resources {
        cpu    = 400
        memory = 512
      }
    }

    task "models" {
      driver = "podman"

      lifecycle {
        hook    = "prestart"
        sidecar = false
      }

      vault {}

      config {
        image        = "docker.io/library/python:3.13-alpine"
        network_mode = "host"
        entrypoint   = ["python3"]
        args         = ["/local/model_sync.py"]
      }

      env {
        BASE_CONFIG = "/local/gateway.json"
        PROVIDERS   = "/local/providers.json"
        OUT_DIR     = "/alloc/data"
        ONCE        = "1"
      }

      template {
        data        = <<EOF
${model_sync_script}
EOF
        destination = "local/model_sync.py"
      }

      template {
        data        = <<EOF
${gateway_json}
EOF
        destination = "local/gateway.json"
      }

      template {
        data        = <<EOF
${providers_json}
EOF
        destination = "local/providers.json"
      }

      ### The provider keys, to ask embark and the local server for their lists.
      template {
        data        = <<EOF
${provider_keys_env}
EOF
        destination = "secrets/providers.env"
        env         = true
      }

      ### 16 MiB measured with 28 models.
      resources {
        cpu    = 20
        memory = 32
      }
    }

    task "model-sync" {
      driver = "podman"

      lifecycle {
        hook    = "poststart"
        sidecar = true
      }

      vault {}

      config {
        image        = "docker.io/library/python:3.13-alpine"
        network_mode = "host"
        entrypoint   = ["python3"]
        args         = ["/local/model_sync.py"]
      }

      env {
        BASE_CONFIG = "/local/gateway.json"
        PROVIDERS   = "/local/providers.json"
        OUT_DIR     = "/alloc/data"
      }

      template {
        data        = <<EOF
${model_sync_script}
EOF
        destination = "local/model_sync.py"
      }

      template {
        data        = <<EOF
${gateway_json}
EOF
        destination = "local/gateway.json"
      }

      template {
        data        = <<EOF
${providers_json}
EOF
        destination = "local/providers.json"
      }

      ### The provider keys, to ask embark and the local server for their lists.
      template {
        data        = <<EOF
${provider_keys_env}
EOF
        destination = "secrets/providers.env"
        env         = true
      }

      ### 16 MiB measured with 28 models.
      resources {
        cpu    = 20
        memory = 32
      }
    }
  }
}
