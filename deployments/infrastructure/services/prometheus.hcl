job "prometheus" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "prometheus" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "ubuntu"
    }

    network {
      port "http" {
        static = 9090
      }
    }

    volume "prometheus_data" {
      type            = "host"
      source          = "prometheus_data"
      access_mode     = "single-node-writer"
      attachment_mode = "file-system"
    }

    task "prometheus" {
      driver = "podman"
      user   = "root"

      service {
        name = "prometheus"
        port = "http"
        tags = ["http", "monitoring"]

        check {
          name     = "prometheus ready"
          type     = "http"
          port     = "http"
          path     = "/-/ready"
          method   = "GET"
          interval = "10s"
          timeout  = "3s"
        }
      }

      config {
        image = "docker.io/prom/prometheus:v3.2.1"
        args = [
          "--config.file=/local/prometheus.yml",
          "--storage.tsdb.path=/prometheus",
          "--storage.tsdb.retention.time=30d",
          "--web.enable-lifecycle",
          "--web.enable-admin-api",
        ]
        ports        = ["http"]
        network_mode = "host"
      }

      volume_mount {
        volume      = "prometheus_data"
        destination = "/prometheus"
      }

      # Reads the OpenObserve token (default/prometheus/openobserve) for
      # remote_write.
      vault {}

      template {
        data = <<EOF
${prometheus_yml}
        EOF

        destination   = "local/prometheus.yml"
        change_mode   = "signal"
        change_signal = "SIGHUP"
      }

      template {
        data          = <<EOF
${prometheus_rules}
        EOF
        destination   = "local/rules.yml"
        change_mode   = "signal"
        change_signal = "SIGHUP"
      }

      # OpenObserve's ingest-only token, in secrets/ where `nomad alloc fs`
      # cannot read it. One line, so no trailing newline joins the password.
      template {
        data          = "{{ with secret \"${openobserve_token_secret}\" }}{{ .Data.data.token }}{{ end }}"
        destination   = "secrets/openobserve_token"
        change_mode   = "signal"
        change_signal = "SIGHUP"
      }

      resources {
        cpu    = 1000
        memory = 1024
      }
    }
  }
}
