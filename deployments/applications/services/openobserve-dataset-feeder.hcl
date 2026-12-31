job "openobserve-dataset-feeder" {
  datacenters = ["localstack"]
  type        = "batch"
  namespace   = "default"

  periodic {
    crons            = ["*/5 * * * *"]
    time_zone        = "Europe/Amsterdam"
    prohibit_overlap = true
  }

  group "feeder" {
    ### orangepi4a, where OpenObserve runs, has no memory to spare.
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "jetson-orin-nano"
    }

    ### The next period sends the same window again, so a failed run needs no
    ### retry of its own.
    restart {
      attempts = 0
      mode     = "fail"
    }

    reschedule {
      attempts  = 0
      unlimited = false
    }

    task "feed" {
      driver = "podman"

      config {
        image        = "docker.io/library/python:3.13-alpine"
        network_mode = "host"
        entrypoint   = ["python3"]
        args         = ["/local/feed.py"]
      }

      vault {}

      template {
        data        = <<EOF
${feed_script}
EOF
        destination = "local/feed.py"
      }

      template {
        data        = <<EOF
{{ with secret "${login_secret}" }}OPENOBSERVE_USER={{ .Data.data.user }}
OPENOBSERVE_TOKEN={{ .Data.data.token }}{{ end }}
EOF
        destination = "secrets/openobserve.env"
        env         = true
      }

      ### A call is missed only when no run succeeds for LOOKBACK_HOURS.
      env {
        OPENOBSERVE_URL = "${openobserve_url}"
        DATASET         = "${dataset}"
        LOOKBACK_HOURS  = "168"
        GUARD_DATASET   = "${guard_dataset}"
        ### Shorter: every prompt is in it, and a run reads all items this new.
        GUARD_LOOKBACK_HOURS = "24"
        LOOP_DATASET         = "${loop_dataset}"
        LOOP_LOOKBACK_HOURS  = "168"
      }

      resources {
        cpu    = 50
        memory = 64
        ### 3,000 long prompts in a day took 71 MB to read.
        memory_max = 256
      }
    }
  }
}
