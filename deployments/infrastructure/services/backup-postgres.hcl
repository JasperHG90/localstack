job "backup-postgres" {
  datacenters = ["localstack"]
  type        = "batch"
  namespace   = "default"

  periodic {
    crons            = ["0 2 * * *"]
    time_zone        = "Europe/Amsterdam"
    prohibit_overlap = true
  }

  group "backup" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "radxa-dragon-q6a"
    }

    task "pgdump" {
      driver = "podman"

      lifecycle {
        hook = "prestart"
      }

      config {
        image        = "docker.io/library/postgres:18"
        network_mode = "host"
        entrypoint   = ["/bin/bash", "-c"]
        ### pipefail: without it the pipe reports gzip's status, and a failed
        ### pg_dumpall passes as a good night.
        args = [<<-EOT
          set -eo pipefail
          f=/alloc/data/pgdumpall-$(date +%Y-%m-%d).sql.gz
          echo "backup-postgres: dumping ${postgres_host}"
          pg_dumpall -h ${postgres_host} | gzip > "$f"
          echo "backup-postgres: dump done, $(du -h "$f" | cut -f1) in $f"
          EOT
        ]
      }

      vault {}

      template {
        data = <<EOF
PGUSER="{{ with secret "${postgres_secret}" }}{{ .Data.data.username }}{{ end }}"
PGPASSWORD="{{ with secret "${postgres_secret}" }}{{ .Data.data.password }}{{ end }}"
EOF

        destination = "secrets/pg.env"
        env         = true
      }

      resources {
        cpu    = 500
        memory = 512
      }
    }

    task "upload" {
      driver = "podman"

      config {
        image      = "docker.io/rclone/rclone:latest"
        entrypoint = ["/bin/sh", "-c"]
        args = [<<-EOT
          set -e
          echo "backup-postgres: uploading"
          rclone copy /alloc/data/ :gcs:${gcs_bucket}/postgres/ --gcs-service-account-file /secrets/gcs-key.json --gcs-bucket-policy-only
          echo "backup-postgres: done"
          EOT
        ]
      }

      ### rclone is silent on success. This prints one stats line when it ends.
      env {
        RCLONE_STATS           = "1h"
        RCLONE_STATS_ONE_LINE  = "true"
        RCLONE_STATS_LOG_LEVEL = "NOTICE"
      }

      vault {}

      template {
        data        = <<EOF
{{ with secret "${gcs_secret}" }}{{ .Data.data.service_account_json }}{{ end }}
EOF
        destination = "secrets/gcs-key.json"
      }

      resources {
        cpu    = 200
        memory = 256
      }
    }
  }
}
