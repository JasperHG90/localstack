job "otel-hostmetrics" {
  datacenters = ["localstack"]
  type        = "system"
  namespace   = "default"

  group "otel-hostmetrics" {
    task "otel-hostmetrics" {
      driver = "podman"

      vault {}

      config {
        # opentelemetry-collector-contrib 0.166.0, pinned by digest alone: the
        # podman driver refuses a reference with both a tag and a digest.
        image        = "ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib@sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f"
        args         = ["--config=/secrets/config.yaml"]
        network_mode = "host"
        volumes      = ["/:/hostfs:ro"]
      }

      # Without GOMEMLIMIT, Go's GC let the collector reach 198 MiB in its first
      # 90 seconds (spike:openobserve-infra-views/6).
      env {
        GOMEMLIMIT = "100MiB"
      }

      # The whole config renders into secrets/, which `nomad alloc fs` cannot
      # read, because it carries the ingest token. The metrics are only the six
      # OpenObserve's Infra > Hosts page reads (spike:openobserve-infra-views/2).
      # Without include_virtual_filesystems the filesystem scraper sends nothing
      # and logs nothing (spike:openobserve-infra-views/4).
      template {
        data        = <<EOF
${config_yaml}
        EOF
        destination = "secrets/config.yaml"
        change_mode = "restart"
      }

      # Memory oversubscription is off on this cluster, so `memory` is the hard
      # cgroup limit. Under 128 MiB the collector peaked at 55 MiB with no OOM
      # kill (spike:openobserve-infra-views/9).
      resources {
        cpu    = 100
        memory = 128
      }
    }
  }
}
