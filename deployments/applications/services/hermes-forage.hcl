# forage reads web pages for Hermes: with plain HTTP, and in a browser when a page needs one.
# It fetches any address a model names, so it holds no token and reaches only the internet.
job "hermes-forage" {
  datacenters = ["localstack"]
  type        = "service"
  node_pool   = "macbook"

  group "forage" {
    network {
      # No dns block: Nomad would mount a resolv.conf from the Mac, which the VM cannot see.
      port "http" {
        static = 3672
        to     = 3672
        # Hermes on the Mac and its chat sandbox are the only callers, so forage asks for no key.
        host_network = "loopback"
      }
    }

    # `delay`: a page that uses up the memory must not end the job.
    restart {
      attempts = 5
      interval = "5m"
      delay    = "2s"
      mode     = "delay"
    }

    service {
      name     = "hermes-forage"
      port     = "http"
      provider = "nomad"

      check {
        type     = "http"
        port     = "http"
        path     = "/health"
        interval = "15s"
        timeout  = "5s"
      }
    }

    task "forage" {
      driver = "docker"

      # GET /admin/requests would show the sandbox which pages Hermes read (ADR 0095).
      env {
        FORAGE_REQLOG = "0"
      }

      config {
        # Release 1.4.5. The image is 3.9 GB.
        image = "ghcr.io/aldemaroc/forage@sha256:fbfa3ef909a02d288ff71f0043075d315502c59b701a26895a2d9e56c7319aa5"
        ports = ["http"]

        # Its own firewall rules hang on this network (macos_node, sandbox.yaml.j2).
        network_mode = "forage"
        # Docker's own resolver on such a network does not answer under gVisor.
        # Each worker opens up to five browser pages. Two use nearly all 4 GB
        # (spike:hermes-forage/6). A shared cache would tell the sandbox what Hermes just read.
        # The greps stop the start when the image's file has changed.
        command = "/bin/sh"
        args = ["-c", <<-EOT
          echo nameserver 1.1.1.1 > /etc/resolv.conf &&
          sed -i '/^server:/,/^[a-z]/s/^  workers: .*/  workers: 1/' /etc/forage/config.yaml &&
          grep -qx '  workers: 1' /etc/forage/config.yaml &&
          sed -i '/^cache:/,/^[a-z]/s/^  enabled: .*/  enabled: false/' /etc/forage/config.yaml &&
          sed -n '/^cache:/,/^[a-z]/p' /etc/forage/config.yaml | grep -qx '  enabled: false' &&
          exec python -m app.main
        EOT
        ]

        # The browser leaves dead processes behind, and something has to clear them.
        init         = true
        pids_limit   = 1024
        cap_drop     = ["ALL"]
        security_opt = ["no-new-privileges"]
      }

      # Also the cap. hermes-runtime has the sum for the VM.
      resources {
        cpu    = 2000
        memory = 4096
      }
    }
  }
}
