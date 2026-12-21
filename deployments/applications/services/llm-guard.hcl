### llm-guard: scores the newest user message of every chat call for
### agentgateway, which calls it as a webhook (services/agentgateway/gateway.yaml).
### Source and tests are in applications/llm-guard/. Each file in
### services/llm-guard/policies/ is one guard.
###
### Its own job and not a sidecar of agentgateway, so a policy change does not
### restart the gateway. When it is down, calls go through unchecked.
job "llm-guard" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "llm-guard" {
    ### On the gateway's node, because both ends use loopback.
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "radxa-dragon-q6a"
    }

    task "llm-guard" {
      driver = "podman"

      config {
        image        = "${llm_guard_image}"
        network_mode = "host"
      }

      ### File name to content, one per guard.
      dynamic "template" {
        for_each = jsondecode(<<EOF
${policies_json}
EOF
        )
        content {
          data        = template.value
          destination = "local/policies/$${template.key}"
          ### A policy may quote curly braces. This text is nothing to fill in.
          left_delimiter  = "[[no-template"
          right_delimiter = "no-template]]"
        }
      }

      env {
        LISTEN_ADDR = "127.0.0.1:${port}"
        POLICY_DIR  = "/local/policies"
        MODEL_URL   = "http://127.0.0.1:${llm_proxy_port}/v1/systemone"
        MODEL       = "${model}"
        ### Every chat call waits for this. The gateway itself gives up at 10s.
        TIMEOUT = "3s"
        ### Alloy on this node takes OTLP over HTTP here.
        TRACES_URL = "http://127.0.0.1:4320/v1/traces"
        ### OpenObserve's judges quote the messages they grade. The gateway
        ### already keeps llm-guard's own calls from coming back: this is the
        ### second lock on that loop.
        SKIP_CALLERS = "llm-guard openobserve"
        GOMEMLIMIT   = "56MiB"
      }

      ### radxa had 66 MB left to reserve and 3.8 GB free on 2026-12-21, so the
      ### reservation is small and the cap is what bounds it. 3 MiB idle.
      resources {
        cpu        = 50
        memory     = 24
        memory_max = 64
      }
    }

    ### Adds this job's Vault token to its model calls, on
    ### 127.0.0.1:${llm_proxy_port} (services/agentgateway/token_proxy.yaml).
    task "llm-token-proxy" {
      driver = "podman"

      lifecycle {
        hook    = "prestart"
        sidecar = true
      }

      vault {
        role = "agentgateway-llm-guard"
      }

      config {
        image        = "cr.agentgateway.dev/agentgateway:v${agentgateway_version}"
        args         = ["-f", "/local/proxy.json"]
        network_mode = "host"
      }

      template {
        data        = <<EOF
${llm_proxy_json}
EOF
        destination = "local/proxy.json"
      }

      ### noop: each poll mints a new token, and the proxy reads the new file by
      ### itself.
      template {
        data        = <<EOF
{{- with secret "identity/oidc/token/agentgateway-llm-guard" }}{{ .Data.token }}{{ end }}
EOF
        destination = "secrets/token"
        change_mode = "noop"
      }

      ### 18 MiB was the most any job's sidecar used in a week.
      resources {
        cpu        = 50
        memory     = 32
        memory_max = 96
      }
    }
  }
}
