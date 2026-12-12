job "bifrost" {
  datacenters = ["localstack"]
  type        = "service"

  group "bifrost" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "${bifrost_hostname}"
    }

    network {
      port "http" {
        static = 8080
      }
    }

    task "bifrost" {
      driver = "podman"

      service {
        name    = "bifrost"
        port    = "http"
        address = "${bifrost_host}"

        # governance.auth_config is enabled, so /metrics requires basic_auth.
        # This service is NOT tagged "prometheus": the shared consul_services
        # job cannot carry per-target basic_auth, so prometheus.hcl scrapes
        # bifrost via a dedicated basic_auth job instead.
        tags = ["http", "llm", "gateway"]

        check {
          type     = "http"
          path     = "/health"
          interval = "30s"
          timeout  = "3s"
        }
      }

      config {
        image        = "docker.io/maximhq/bifrost:v${bifrost_version}"
        network_mode = "host"

        # config.json seeds providers and keys and updates them, but it is
        # NOT authoritative for deletions: source_of_truth defaults to
        # "split", and while a provider's settings here (all but its keys)
        # are unchanged, the merge keeps any key the store holds that this
        # file omits (v2.7.0 lib/config.go, reconcileProviderKeys). Changing
        # those settings drops such keys instead (mergeProviderKeys). So a
        # key dropped on its own keeps routing until it is also deleted
        # from the store, with DELETE /api/providers/{provider}/keys/{key_id}.
        # A provider made in the UI and absent here is never pruned. The
        # config_store is Postgres (persistent) so governance virtual keys
        # survive restarts and the admin UI can manage them; the logs_store
        # stays SQLite on the anonymous /app/data volume, rebuilt per alloc.
        volumes = [
          "local/config.json:/app/data/config.json",
        ]
      }

      env {
        APP_HOST = "0.0.0.0"
        APP_PORT = "8080"
      }

      vault {
        role = "${bifrost_vault_role}"
      }

      # --- provider API keys + admin creds (resolved by Bifrost via env. references) ---
      # PG_USER and PG_PASSWORD come from a Vault lease. Renewals keep them;
      # a new user (at the role's max_ttl) re-renders this and restarts the task.
      template {
        data        = <<EOF
{{- with secret "${bifrost_credentials_secret}" }}
BIFROST_ADMIN_USERNAME={{ .Data.data.username }}
BIFROST_ADMIN_PASSWORD={{ .Data.data.password }}
{{- end }}
{{- with secret "${ollama_personal_secret}" }}
OLLAMA_KEY_PERSONAL={{ .Data.data.API_KEY }}
{{- end }}
{{- with secret "${ollama_xebia_secret}" }}
OLLAMA_KEY_XEBIA={{ .Data.data.API_KEY }}
{{- end }}
{{- with secret "${gemini_secret}" }}
GEMINI_API_KEY={{ .Data.data.GOOGLE_API_KEY }}
{{- end }}
{{- with secret "${embark_key_secret}" }}
EMBARK_API_KEY={{ .Data.data.API_KEY }}
{{- end }}
{{- with secret "${typesafe_secret}" }}
TYPESAFE_API_KEY={{ .Data.data.TYPESAFE_API_KEY }}
{{- end }}
{{- with secret "${local_secret}" }}
LOCAL_API_KEY={{ .Data.data.API_KEY }}
{{- end }}
PG_HOST=${bifrost_postgres_host}
{{- with secret "${bifrost_db_secret}" }}
PG_USER={{ .Data.username }}
PG_PASSWORD={{ .Data.password }}
{{- end }}
EOF
        destination = "secrets/bifrost.env"
        env         = true
      }

      # --- gateway routing policy: two weighted Ollama Cloud keys
      #     (personal + xebia accounts). Gemini is addressed directly
      #     by consumers via the "gemini/" model prefix.
      #
      #     embark is a custom provider, not a built-in one: it speaks the
      #     OpenAI wire format, so `base_provider_type` is openai and
      #     `base_url` points at the Jetson. It serves /v1/embeddings and
      #     /v1/rerank and nothing else, so those two are allowed and the rest
      #     are refused here rather than routed to a 404. Callers reach it as
      #     "embark/<served-name>", where the served names come from
      #     services/embark/models.json -- "embark/embedding" and
      #     "embark/reranker" today.
      #
      #     local is the operator's LAN LLM server, the same shape as embark
      #     but for chat and responses. Bifrost lowercases every provider
      #     name in this file, so it cannot be "Local" as made in the UI;
      #     callers send "local/<model>".
      #
      #     Bifrost's rerank schema takes `documents` as either bare strings
      #     or objects from 2.0.0, which added RerankDocument.UnmarshalJSON.
      #     Through 1.6.11 it took objects only, and rejected
      #     {"documents":["..."]} with a flat 400 "Invalid request payload"
      #     that names no field, before the request reached embark. That
      #     version boundary is why U7 exists. The reranker returns raw
      #     logits, so a negative relevance_score is normal and not an error.
      #
      #     allow_private_network is required, not optional. Bifrost 1.5.9
      #     added an SSRF guard that refuses RFC1918 destinations by default,
      #     so without it every call here fails with "connection to private IP
      #     192.168.2.46 is not allowed". embark and local are the only
      #     providers on the LAN; every other one is a public endpoint.
      #
      #     The otel plugin sends gen_ai spans to the Alloy on this node
      #     (loopback gRPC, hence host networking). The plugin row lives in
      #     the Postgres store, so deleting the entry leaves it running: turn
      #     it off with "enabled": false. The empty include filter drops the
      #     24 plugin.* hook spans per call. disable_root_span_content keeps
      #     the root span's estimated tokens at 0, so token totals stay right.
      #     apply_trace_dimensions_to_child_spans copies each x-bf-dim-*
      #     header onto the chat span, which carries the agent, so a caller's
      #     session dimension reaches it. Bifrost skips names under reserved
      #     prefixes such as gen_ai. and session., so callers send
      #     traceloop.association.properties.session_id. Alloy strips the
      #     root span's gen_ai keys on the way to OpenObserve, so each call
      #     counts once there. ---
      template {
        data = <<EOF
${config_json}
EOF

        destination = "local/config.json"
      }

      resources {
        cpu    = 600
        memory = 512
      }
    }
  }
}
