### MLflow 3, for LLM traces, behind Vault sign-in through mlflow-oidc-auth.
###
### The UI, the REST API and /v1/traces need a credential
### (spike:mlflow-tracing/3): a browser session from the `vault` provider, a
### plugin access token sent as basic auth, or an identity token from the
### `vault-workload` provider as a bearer.
###
### Nothing lives on this node. Runs and traces are in Postgres `mlflow`, the
### plugin's users, access tokens and sessions in Postgres `mlflow_auth`, and
### artifacts in the `mlflow` bucket. A restart costs nobody a token.
job "mlflow" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "mlflow" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "orangepi4a"
    }

    network {
      port "http" {
        static = 5050
      }
    }

    task "mlflow" {
      driver = "podman"

      ### A new KEK passphrase changes this, so Terraform waits for the
      ### allocation that has it before rewriting the gateway secret
      ### (services.tf).
      meta {
        kek_sha256 = "${kek_sha256}"
      }

      vault {}

      service {
        name    = "mlflow"
        port    = "http"
        address = "192.168.2.29"

        tags = ["http", "ml", "tracing"]

        ### /health needs no credential. The UI and the API answer 401 to a
        ### check.
        check {
          name     = "mlflow alive"
          type     = "http"
          port     = "http"
          path     = "/health"
          method   = "GET"
          interval = "30s"
          timeout  = "5s"
        }
      }

      ### The image is upstream MLflow plus the plugin and a Postgres driver,
      ### from a hash-locked set (services/mlflow/).
      ###
      ### One worker: the plugin runs its Alembic migration in each worker as
      ### it starts, with no lock, so two workers on a fresh `mlflow_auth` can
      ### race and fail the first boot. One person's traces need no more.
      ###
      ### --allowed-hosts and --cors-allowed-origins name the edge hostname.
      ### MLflow's defaults admit only localhost and private addresses, so
      ### without them it refuses every request HAProxy forwards. The
      ### allowed hosts also name 127.0.0.1:5050, where MLflow's own jobs call
      ### the gateway (MLFLOW_GATEWAY_URI below).
      config {
        image   = "${mlflow_image}"
        command = "mlflow"
        args = [
          "server", "--app-name", "oidc-auth",
          "--host", "0.0.0.0", "--port", "5050", "--workers", "1",
          "--artifacts-destination", "s3://mlflow/", "--serve-artifacts",
          "--allowed-hosts", "${public_host},127.0.0.1:5050",
          "--cors-allowed-origins", "https://${public_host}",
        ]
        network_mode = "host"
      }

      ### OIDC_SCOPE leaves out `profile`, which Vault's lab provider does not
      ### advertise, so asking for it fails every sign-in.
      ###
      ### Both group lists name the tiers the Vault client's `operators`
      ### assignment admits (infrastructure/oidc.tf), and everyone admitted is
      ### an MLflow admin. A narrower tier needs its own Vault group first.
      ###
      ### TRUSTED_PROXIES is HAProxy. The plugin builds its callback URL from
      ### X-Forwarded-Proto, and only trusts that header from this address.
      env {
        AUTH_PROVIDERS_FILE     = "/local/auth-providers.json"
        OIDC_SCOPE              = "openid email groups"
        OIDC_USERNAME_FIELD     = "email"
        OIDC_DISPLAY_NAME_FIELD = "email"
        OIDC_GROUP_NAME         = "developer,admin"
        OIDC_ADMIN_GROUP_NAME   = "developer,admin"
        ### Terraform's endpoint script calls MLflow with a Vault identity token
        ### whose user exists only once the plugin provisions it from that token.
        OIDC_PROVISION_ON_BEARER_AUTH = "true"
        TRUSTED_PROXIES               = "192.168.2.30"
        SESSION_COOKIE_SECURE         = "true"

        MLFLOW_S3_ENDPOINT_URL = "http://${seaweedfs_host}:8333"

        ### A judge given `openai:/ollama/<model>` calls Bifrost directly, on
        ### the `mlflow` key (Ollama only).
        OPENAI_BASE_URL    = "http://192.168.2.50:8080/v1"
        AWS_DEFAULT_REGION = "us-east-1"

        ### Judges and Detect Issues on the `bifrost` gateway endpoint run as
        ### jobs that call this server's /gateway/ as MLFLOW_TRACKING_USERNAME,
        ### with the internal token from secrets/mlflow.env as the password.
        ### That user is the one the infrastructure root's `mlflow-terraform`
        ### identity-token role provisions, and it owns the endpoint
        ### (spike:mlflow-gateway-endpoint/2). Jobs otherwise call
        ### 0.0.0.0:5050, which --allowed-hosts refuses. The endpoint reaches
        ### Bifrost over plain http on a private address, which MLflow refuses
        ### unless the two API_BASE variables allow it.
        MLFLOW_TRACKING_USERNAME                  = "terraform@mlflow.lab"
        MLFLOW_GATEWAY_URI                        = "http://127.0.0.1:5050"
        MLFLOW_GATEWAY_API_BASE_ALLOWED_SCHEMES   = "http,https"
        MLFLOW_GATEWAY_API_BASE_ALLOW_PRIVATE_IPS = "true"

        ### The default Huey engine starts one consumer process per job type,
        ### 1.64 GiB before any job runs, and OOM-looped this task at 768 MB.
        ### The executor engine runs every type from one process, about 730 MB
        ### (spike:mlflow-oom/3, spike:mlflow-oom/4). Each job is a subprocess
        ### of about 200 MB, and each type defaults to 5 or 10 at once, so all
        ### three caps hold each type to one. It still starts the Huey
        ### periodic consumer: it ignores MLFLOW_SERVER_JOB_ENABLE_PERIODIC_TASKS.
        MLFLOW_SERVER_JOB_EXECUTION_ENGINE                  = "executor"
        MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS              = "1"
        MLFLOW_SERVER_ONLINE_SCORING_MAX_WORKERS            = "1"
        MLFLOW_SERVER_SCHEDULED_ISSUE_DETECTION_MAX_WORKERS = "1"
      }

      template {
        data        = <<-EOF
        {{- with secret "${mlflow_db_secret}" }}
        MLFLOW_BACKEND_STORE_URI=postgresql+psycopg2://{{ .Data.data.username }}:{{ .Data.data.password }}@${postgres_host}:5432/mlflow
        OIDC_USERS_DB_URI=postgresql+psycopg2://{{ .Data.data.username }}:{{ .Data.data.password }}@${postgres_host}:5432/mlflow_auth
        {{- end }}
        {{- with secret "${mlflow_config_secret}" }}
        SECRET_KEY={{ .Data.data.secret_key }}
        _MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN={{ .Data.data.internal_gateway_token }}
        MLFLOW_TRACKING_PASSWORD={{ .Data.data.internal_gateway_token }}
        MLFLOW_CRYPTO_KEK_PASSPHRASE={{ .Data.data.kek_passphrase }}
        {{- end }}
        {{- with secret "${mlflow_s3_secret}" }}
        AWS_ACCESS_KEY_ID={{ .Data.data.access_key }}
        AWS_SECRET_ACCESS_KEY={{ .Data.data.secret_key }}
        {{- end }}
        EOF
        destination = "secrets/mlflow.env"
        env         = true
        change_mode = "restart"
      }

      ### Written by the infrastructure root when Vault mints the client.
      template {
        data        = <<-EOF
        {{- with secret "${mlflow_oidc_client}" }}
        OIDC_CLIENT_SECRET_VAULT={{ .Data.data.client_secret }}
        {{- end }}
        EOF
        destination = "secrets/mlflow-oidc.env"
        env         = true
        change_mode = "restart"
      }

      template {
        data        = <<-EOF
        {{- with secret "${mlflow_bifrost_secret}" }}
        OPENAI_API_KEY={{ .Data.data.API_KEY }}
        {{- end }}
        EOF
        destination = "secrets/mlflow-bifrost.env"
        env         = true
        change_mode = "restart"
      }

      ### The plugin picks a provider by the token's exact `iss`, so each
      ### issuer must match Vault's byte for byte. `vault` is browser sign-in
      ### through the lab provider, and its callback is /callback/vault.
      ### `vault` sets admin_source "claims": the plugin defaults every provider
      ### not named `default` to "none", so without it no sign-in is ever admin.
      ### `vault-workload` takes identity tokens minted for audience `mlflow`,
      ### such as the infrastructure root's `mlflow-terraform` role. The
      ### plugin logs at start that it could not register a client for
      ### `vault-workload`. That is expected: it is not interactive, so it has
      ### no client to register.
      template {
        data        = <<-EOF
        {{- with secret "${mlflow_oidc_client}" }}
        [
          {
            "id": "vault",
            "type": "oidc",
            "display_name": "Vault",
            "admin_source": "claims",
            "issuer": "${vault_oidc_issuer}",
            "discovery_url": "${vault_oidc_issuer}/.well-known/openid-configuration",
            "client_id": "{{ .Data.data.client_id }}",
            "audience": "{{ .Data.data.client_id }}"
          },
          {
            "id": "vault-workload",
            "type": "oidc",
            "interactive": false,
            "issuer": "${vault_identity_issuer}",
            "discovery_url": "${vault_identity_issuer}/.well-known/openid-configuration",
            "audience": "mlflow"
          }
        ]
        {{- end }}
        EOF
        destination = "local/auth-providers.json"
        change_mode = "restart"
      }

      ### `memory` is the enforced cap: oversubscription is off, see
      ### services/embark.hcl.
      resources {
        cpu    = 1000
        memory = 1536
      }
    }
  }
}
