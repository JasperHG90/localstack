# What node-exporter, alloy and otel-hostmetrics are on the other nodes. Native, because a
# container here runs in a VM and would measure that. macos_node installs the programs.
job "macbook-observability" {
  datacenters = ["localstack"]
  node_pool   = "macbook"
  type        = "system"
  namespace   = "default"

  group "observability" {
    network {
      port "node_exporter" {
        static = 9100
      }

      port "alloy" {
        static       = 12345
        host_network = "loopback"
      }

      port "otlp_grpc" {
        static       = 4319
        host_network = "loopback"
      }

      port "otlp_http" {
        static       = 4320
        host_network = "loopback"
      }
    }

    # A system job's failed allocation stays down until the job changes.
    restart {
      attempts = 2
      interval = "30m"
      delay    = "15s"
      mode     = "delay"
    }

    task "node-exporter" {
      driver = "raw_exec"

      config {
        command = "/opt/nomad/node_exporter-1.13.1/node_exporter"
        args = [
          "--web.listen-address=:9100",
          # These volumes share one disk with /, so a full disk would give one alert each.
          "--collector.filesystem.mount-points-exclude=^/(dev|System/Volumes/.+)$",
          # It gives the serial number of the battery.
          "--no-collector.powersupplyclass",
        ]
      }

      resources {
        cpu    = 50
        memory = 64
      }
    }

    task "otel-hostmetrics" {
      driver = "raw_exec"

      vault {}

      config {
        command = "/opt/nomad/otelcol-contrib-0.166.0/otelcol-contrib"
        args    = ["--config=$${NOMAD_SECRETS_DIR}/config.yaml"]
      }

      env {
        GOMEMLIMIT = "100MiB"
      }

      template {
        data        = <<EOF
${otel_config}
        EOF
        destination = "secrets/config.yaml"
        change_mode = "restart"
      }

      resources {
        cpu    = 100
        memory = 128
      }
    }

    task "alloy" {
      driver = "raw_exec"

      vault {}

      config {
        command = "/opt/nomad/alloy-1.19.2/alloy"
        args = [
          "run",
          "--server.http.listen-addr=127.0.0.1:12345",
          "--storage.path=/opt/nomad/alloy-data",
          "--disable-reporting",
          # loki.enrich is experimental in v1.19.2.
          "--stability.level=experimental",
          "$${NOMAD_TASK_DIR}/config.alloy",
        ]
      }

      env {
        GOMEMLIMIT = "200MiB"
      }

      template {
        data        = <<EOF
${alloy_config}
        EOF
        destination = "local/config.alloy"
        change_mode = "restart"
      }

      # One line, so no trailing newline joins the password.
      template {
        data        = "{{ with secret \"${openobserve_token_secret}\" }}{{ .Data.data.token }}{{ end }}"
        destination = "secrets/openobserve_token"
        change_mode = "restart"
      }

      resources {
        cpu    = 200
        memory = 256
      }
    }

    # Writes which job each allocation belongs to, for Alloy. Its own token may only read jobs.
    task "nomad-allocs" {
      driver = "raw_exec"

      identity {
        env = true
      }

      env {
        NODE_ID      = "$${node.unique.id}"
        TARGETS_FILE = "$${NOMAD_ALLOC_DIR}/nomad_allocs.json"
      }

      config {
        command = "/usr/bin/python3"
        args    = ["$${NOMAD_TASK_DIR}/nomad_alloc_targets.py"]
      }

      template {
        left_delimiter  = "<<<<"
        right_delimiter = ">>>>"
        destination     = "local/nomad_alloc_targets.py"
        data            = <<EOSCRIPT
${nomad_alloc_targets_script}
EOSCRIPT
      }

      resources {
        cpu    = 20
        memory = 32
      }
    }
  }
}
