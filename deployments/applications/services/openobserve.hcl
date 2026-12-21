### OpenObserve: the trace store, in the orangepi4a slot MLflow left (ADR 0043).
### One process in local mode: SQLite metadata and the WAL on the host volume,
### data in the `openobserve` SeaweedFS bucket. The Enterprise build, free under
### 50 GB/day, for roles below admin; its EULA requires ZO_TELEMETRY on (ADR 0045).
### Roles are checked against OpenFGA on loopback (openfga.hcl).
###
### The UI and OTLP/HTTP ingest share port 5080. Browsers reach it through the
### edge (HAProxy) with no proxy in front, and OpenObserve signs them in itself:
### through Dex (dex.hcl) or with the root password.
job "openobserve" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "openobserve" {
    count = 1

    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "orangepi4a"
    }

    network {
      port "http" {
        static = 5080
      }
      # OpenObserve binds its gRPC listener whether or not anything uses it,
      # so the port is declared to keep Nomad from handing it to another job.
      port "grpc" {
        static = 5081
      }
      port "llm_proxy" {
        static = 18080
      }
    }

    volume "openobserve_data" {
      type            = "host"
      source          = "openobserve_data"
      access_mode     = "single-node-writer"
      attachment_mode = "file-system"
    }

    task "openobserve" {
      driver = "podman"

      vault {}

      ### Keyless SeaweedFS access. Field-by-field rationale is in
      ### docs/explanation/workload-identity.md; only what is specific to
      ### openobserve is here. The image runs as root, so Nomad leaves the JWT readable.
      identity {
        name        = "seaweedfs"
        aud         = ["seaweedfs"]
        file        = true
        filepath    = "secrets/nomad_seaweedfs.jwt"
        ttl         = "1h"
        change_mode = "noop"
      }

      ### No S3 key is set, so object_store's from_env() takes the web
      ### identity path (spike:mlflow-to-openobserve/3). The `openobserve`
      ### role's trust policy requires this job's nomad_job_id and sub
      ### (ADR 0017).
      ###
      ### AWS_ENDPOINT_URL_STS must be HTTPS: object_store refuses a plain-http
      ### STS call, so it goes through the s3.lab edge route. S3 data goes
      ### straight to SeaweedFS on port 8333 (object_store allows http there),
      ### so trace traffic never crosses HAProxy on firebat.
      ###
      ### ZO_DISK_CACHE_MAX_SIZE is in MB. Unset, the cache may take half the
      ### free space of the disk under the host volume, which is the disk
      ### SeaweedFS stores every bucket on.
      ###
      ### The log detail shows "View Trace" for a row's trace_id column only
      ### with service streams off (spike:openobserve-log-trace-links/2). It
      ### loses the "Correlated" tabs, which a nomad row cannot fill anyway.
      ### That button starts on the first trace stream by name, _evaluator, and
      ### no setting changes it, so openobserve/cross_links.json adds a link
      ### that always opens the default stream.
      ###
      ### RUST_LOG is warn (OpenObserve reads no ZO_LOG_LEVEL): at info, OpenObserve's access and search lines
      ### were about 84,000 an hour, 80% of the nomad stream, and Alloy shipped
      ### them back into OpenObserve.
      env {
        ZO_LOCAL_MODE                    = "true"
        ZO_LOCAL_MODE_STORAGE            = "s3"
        ZO_DATA_DIR                      = "/data/"
        ZO_S3_PROVIDER                   = "s3"
        ZO_S3_SERVER_URL                 = "http://${s3_host}:8333"
        ZO_S3_REGION_NAME                = "us-east-1"
        ZO_S3_BUCKET_NAME                = "${s3_bucket}"
        ZO_S3_FEATURE_FORCE_HOSTED_STYLE = "false"
        ZO_COMPACT_DATA_RETENTION_DAYS   = "30"
        ZO_DISK_CACHE_MAX_SIZE           = "4096"
        ZO_WEB_URL                       = "https://openobserve.lab.orangecluster.nl"
        ZO_TELEMETRY                     = "true"
        O2_OPENFGA_ENABLED               = "true"
        O2_OPENFGA_BASE_URL              = "http://127.0.0.1:8080"
        O2_OPENFGA_AUTH_METHOD           = "api_token"
        O2_SERVICE_STREAMS_ENABLED       = "false"
        ZO_ENABLE_CROSS_LINKING          = "true"
        RUST_LOG                         = "warn"
        AWS_WEB_IDENTITY_TOKEN_FILE      = "/secrets/nomad_seaweedfs.jwt"
        AWS_ROLE_ARN                     = "arn:aws:iam::role/openobserve"
        AWS_ROLE_SESSION_NAME            = "openobserve"
        AWS_ENDPOINT_URL_STS             = "https://s3.lab.orangecluster.nl"
        ### Off until a lighter agent ships: o2-ai's opencode was OOM-killed at
        ### 990 MB on jetson-orin-nano (.okf/components/openobserve.md).
        O2_AI_ENABLED = "false"
        ### The model provider calls agentgateway through the llm-token-proxy task
        ### below: the SSRF guard refuses every private IP, and loopback is the
        ### one exception it has (spike:openobserve-model-provider/1). It also
        ### opens 127.0.0.1 to webhooks, hence OpenFGA's key in openfga.env.
        ZO_SSRF_ALLOW_LOOPBACK = "true"
        ### Sign-in through Dex, which signs people in through Vault: Vault's
        ### opaque access token is not a JWT, so OpenObserve cannot use Vault
        ### directly (spike:openobserve-enterprise/3 and 4). The issuer is the
        ### public URL, so OpenObserve's own token and key calls loop through
        ### the edge. A Vault group reaches only a custom role of the same
        ### name, so group `fulladmin` maps to that role and everyone else is
        ### a viewer (spike:openobserve-enterprise/10). Native login keeps the
        ### root password working. If Dex's database is lost, restart this
        ### job: OpenObserve caches Dex's keys and never refetches on an
        ### unknown one (spike:openobserve-enterprise/11).
        O2_DEX_ENABLED              = "true"
        O2_DEX_BASE_URL             = "${dex_issuer}"
        O2_DEX_CLIENT_ID            = "openobserve"
        O2_DEX_REDIRECT_URL         = "${dex_redirect_url}"
        O2_CALLBACK_URL             = "https://openobserve.lab.orangecluster.nl/web/cb"
        O2_DEX_SCOPES               = "openid profile email groups offline_access"
        O2_DEX_GROUP_CLAIM          = "groups"
        O2_DEX_DEFAULT_ORG          = "default"
        O2_DEX_DEFAULT_ROLE         = "viewer"
        O2_MAP_GROUP_TO_ROLE        = "true"
        O2_DEX_NATIVE_LOGIN_ENABLED = "true"
      }

      template {
        data        = <<-EOH
        O2_DEX_CLIENT_SECRET="{{ with secret "${dex_client_secret}" }}{{ .Data.data.secret }}{{ end }}"
        EOH
        destination = "secrets/dex.env"
        env         = true
      }

      template {
        data        = <<-EOH
        O2_OPENFGA_API_TOKEN="{{ with secret "${fga_key_secret}" }}{{ .Data.data.key }}{{ end }}"
        EOH
        destination = "secrets/openfga.env"
        env         = true
      }

      ### OpenObserve creates the root user from these on its first start
      ### only. Rotating the secret afterwards changes nothing until the user
      ### is changed in OpenObserve too.
      template {
        data        = <<-EOH
        ZO_ROOT_USER_EMAIL="{{ with secret "${root_secret}" }}{{ .Data.data.email }}{{ end }}"
        ZO_ROOT_USER_PASSWORD="{{ with secret "${root_secret}" }}{{ .Data.data.password }}{{ end }}"
        EOH
        destination = "secrets/root.env"
        env         = true
      }

      service {
        name = "openobserve"
        port = "http"
        tags = ["http", "monitoring"]

        check {
          name     = "openobserve health"
          type     = "http"
          port     = "http"
          path     = "/healthz"
          method   = "GET"
          interval = "15s"
          timeout  = "3s"
        }
      }

      config {
        ### Pinned by digest ALONE (tag v1.2.0). A reference carrying both a
        ### tag and a digest is rejected by the podman driver at run time.
        image        = "public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc"
        ports        = ["http", "grpc"]
        network_mode = "host"
      }

      volume_mount {
        volume      = "openobserve_data"
        destination = "/data"
      }

      ### 1536 MB, the size MLflow held in this slot. At 1024 a 24-hour search
      ### over a day of logs OOM-killed OpenObserve, which stops all ingest;
      ### at 1536 the same searches peaked near 1240 MiB with no OOM
      ### (spike:openobserve-log-dashboards/4, spike:openobserve-logs/8 and 9).
      ### OpenObserve sizes its caches from the limit, so no ZO_* change.
      ### cpu is a share, not a ceiling: nothing sets cpu_hard_limit. 2000
      ### lets OpenObserve win when orangepi4a is busy.
      resources {
        cpu    = 2000
        memory = 1536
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
        role = "agentgateway-openobserve"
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
{{- with secret "identity/oidc/token/agentgateway-openobserve" }}{{ .Data.token }}{{ end }}
EOF
        destination = "secrets/token"
        change_mode = "noop"
      }

      ### 81 MiB peak with 6 parallel calls of 3 MB.
      resources {
        cpu    = 50
        memory = 96
      }
    }
  }
}
