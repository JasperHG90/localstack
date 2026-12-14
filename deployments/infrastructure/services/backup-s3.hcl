job "backup-s3" {
  datacenters = ["localstack"]
  type        = "batch"
  namespace   = "default"

  periodic {
    crons            = ["0 3 * * *"]
    time_zone        = "Europe/Amsterdam"
    prohibit_overlap = true
  }

  group "backup" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "radxa-dragon-q6a"
    }

    task "sync" {
      driver = "podman"

      config {
        image        = "docker.io/rclone/rclone:latest"
        network_mode = "host"
        entrypoint   = ["/bin/sh", "-c"]
        ### Every bucket is attempted, and one failed sync still fails the run.
        ### The GCS prefix minio/ is named after the store this job first
        ### backed up, and kept so the backup history carries on.
        ### openobserve keeps 30 days and is not backed up.
        ### OpenViking stores each directory as a zero-byte key ending in `/`.
        ### Without the two marker flags rclone drops them, empty directories
        ### vanish on restore, and `rclone check` still passes
        ### (spike:seaweedfs-cutover-openviking/2).
        ### rclone is silent on success, so the echo lines and the stats line
        ### the env block turns on are what show in OpenObserve that a night ran.
        args = [<<-EOT
          rc=0
          echo "backup-s3: syncing openviking"
          rclone sync seaweedfs:openviking gcs:${gcs_bucket}/minio/openviking/ --create-empty-src-dirs --gcs-directory-markers --config /secrets/rclone.conf || rc=1
          echo "backup-s3: syncing openviking-v2"
          rclone sync seaweedfs:openviking-v2 gcs:${gcs_bucket}/minio/openviking-v2/ --create-empty-src-dirs --gcs-directory-markers --config /secrets/rclone.conf || rc=1
          echo "backup-s3: syncing registry"
          rclone sync seaweedfs:registry gcs:${gcs_bucket}/minio/registry/ --create-empty-src-dirs --gcs-directory-markers --config /secrets/rclone.conf || rc=1
          echo "backup-s3: syncing models"
          rclone sync seaweedfs:models gcs:${gcs_bucket}/minio/models/ --create-empty-src-dirs --gcs-directory-markers --config /secrets/rclone.conf || rc=1
          echo "backup-s3: syncing datalake"
          rclone sync seaweedfs:datalake gcs:${gcs_bucket}/minio/datalake/ --create-empty-src-dirs --gcs-directory-markers --config /secrets/rclone.conf || rc=1
          echo "backup-s3: done, exit $rc"
          exit $rc
          EOT
        ]
      }

      env {
        RCLONE_STATS           = "1h"
        RCLONE_STATS_ONE_LINE  = "true"
        RCLONE_STATS_LOG_LEVEL = "NOTICE"
      }

      vault {}

      template {
        data = <<EOF
[seaweedfs]
type = s3
provider = SeaweedFS
access_key_id = {{ with secret "${seaweedfs_secret}" }}{{ .Data.data.access_key }}{{ end }}
secret_access_key = {{ with secret "${seaweedfs_secret}" }}{{ .Data.data.secret_key }}{{ end }}
endpoint = http://${seaweedfs_host}:8333

[gcs]
type = google cloud storage
service_account_file = /secrets/gcs-key.json
bucket_policy_only = true
EOF

        destination = "secrets/rclone.conf"
      }

      template {
        data        = <<EOF
{{ with secret "${gcs_secret}" }}{{ .Data.data.service_account_json }}{{ end }}
EOF
        destination = "secrets/gcs-key.json"
      }

      resources {
        cpu    = 1000
        memory = 512
      }
    }
  }
}
