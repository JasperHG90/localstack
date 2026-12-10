job "openobserve-watcher" {
  datacenters = ["localstack"]
  type        = "batch"
  namespace   = "default"

  ### Every OpenObserve alert dies with OpenObserve, so this checks it from
  ### another node. It cannot catch a lab-wide outage: with firebat down there
  ### is no Nomad server to launch it.
  periodic {
    crons            = ["*/5 * * * *"]
    time_zone        = "Europe/Amsterdam"
    prohibit_overlap = true
  }

  group "watcher" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "jetson-orin-nano"
    }

    ### A failed run waits for the next period. A restart inside the same
    ### child would hold prohibit_overlap and skip the next check.
    restart {
      attempts = 0
      mode     = "fail"
    }

    reschedule {
      attempts  = 0
      unlimited = false
    }

    ### Each periodic child gets a fresh alloc dir, so the last result lives
    ### here: one file holding `up` or `down`.
    volume "state" {
      type            = "host"
      source          = "openobserve_watcher_state"
      access_mode     = "single-node-writer"
      attachment_mode = "file-system"
    }

    task "check" {
      driver = "podman"

      ### The image runs as a non-root user, and the mkdir volume is owned by
      ### root.
      user = "root"

      config {
        ### Pinned by digest ALONE (tag 8.17.0, multi-arch index).
        image        = "docker.io/curlimages/curl@sha256:935d9100e9ba842cdb060de42472c7ca90cfe9a7c96e4dacb55e79e560b3ff40"
        network_mode = "host"
        entrypoint   = ["/bin/sh"]
        args         = ["/local/check.sh"]
      }

      volume_mount {
        volume      = "state"
        destination = "/state"
      }

      vault {}

      template {
        data = <<-EOF
${check_script}
        EOF

        destination = "local/check.sh"
        perms       = "0755"
      }

      template {
        data = <<-EOF
url = "https://api.telegram.org/bot{{ with secret "${telegram_secret}" }}{{ .Data.data.bot_token }}{{ end }}/sendMessage"
        EOF

        destination = "secrets/telegram.curl"
      }

      env {
        HEALTHZ_URL      = "${healthz_url}"
        STATE_FILE       = "/state/openobserve"
        TELEGRAM_CONFIG  = "/secrets/telegram.curl"
        TELEGRAM_CHAT_ID = "${telegram_alert_chat_id}"
      }

      resources {
        cpu    = 50
        memory = 32
      }
    }
  }
}
