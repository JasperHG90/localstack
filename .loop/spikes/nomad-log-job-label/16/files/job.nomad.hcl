job "spike-sidecar-restart" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "pull" {
    count = 1
    constraint {
      attribute = "${attr.unique.hostname}"
      value     = "jetson-orin-nano"
    }
    reschedule {
      attempts  = 0
      unlimited = false
    }

    task "main" {
      driver = "podman"
      config {
        image   = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
        command = "python3"
        args    = ["-c", "import time; time.sleep(900)"]
      }
      resources {
        cpu    = 20
        memory = 16
      }
    }

    # Fails every start: an image tag that does not exist.
    task "side" {
      driver = "podman"
      lifecycle {
        hook    = "poststart"
        sidecar = true
      }
      restart {
        attempts = 1
        interval = "1m"
        delay    = "5s"
        mode     = "delay"
      }
      config {
        image = "docker.io/library/python:njl-spike-no-such-tag"
      }
      resources {
        cpu    = 20
        memory = 16
      }
    }
  }

  group "crash" {
    count = 1
    constraint {
      attribute = "${attr.unique.hostname}"
      value     = "jetson-orin-nano"
    }
    reschedule {
      attempts  = 0
      unlimited = false
    }

    task "main" {
      driver = "podman"
      config {
        image   = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
        command = "python3"
        args    = ["-c", "import time; time.sleep(900)"]
      }
      resources {
        cpu    = 20
        memory = 16
      }
    }

    # Pulls, then exits 1 every time.
    task "side" {
      driver = "podman"
      lifecycle {
        hook    = "poststart"
        sidecar = true
      }
      restart {
        attempts = 1
        interval = "1m"
        delay    = "5s"
        mode     = "delay"
      }
      config {
        image   = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
        command = "python3"
        args    = ["-c", "raise SystemExit(1)"]
      }
      resources {
        cpu    = 20
        memory = 16
      }
    }
  }
}
