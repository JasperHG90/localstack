job "otel-postgres" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "otel-postgres" {
    count = 1

    ### firebat runs the Postgres it scrapes, but its CPU is fully reserved.
    ### ubuntu (192.168.2.47) is on OpenObserve's 5080 allow list, and the
    ### operator chose it over jetson-orin-nano on 2026-12-11.
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "ubuntu"
    }

    task "otel-postgres" {
      driver = "podman"

      vault {}

      config {
        # opentelemetry-collector-contrib 0.166.0, the image otel-hostmetrics
        # pins. Digest alone: the podman driver refuses a tag and a digest.
        image        = "ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib@sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f"
        args         = ["--config=/local/config.yaml"]
        network_mode = "host"
      }

      env {
        GOMEMLIMIT = "100MiB"
      }

      template {
        data        = <<-EOF
        PG_PASSWORD={{ with secret "${db_secret}" }}{{ .Data.data.password }}{{ end }}
        O2_TOKEN={{ with secret "${openobserve_token_secret}" }}{{ .Data.data.token }}{{ end }}
        EOF
        destination = "secrets/collector.env"
        env         = true
        change_mode = "restart"
      }

      template {
        data        = <<-EOF
${config_yaml}
        EOF
        destination = "local/config.yaml"
        change_mode = "restart"
      }

      # Memory oversubscription is off on this cluster, so `memory` is the hard
      # cgroup limit. With 10 s polls and the same metrics the collector peaked
      # at 92 MiB under 128 (spike:openobserve-databases-metrics/3).
      resources {
        cpu    = 100
        memory = 128
      }
    }
  }
}
