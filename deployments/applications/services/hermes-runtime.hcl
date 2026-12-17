job "hermes-runtime" {
  datacenters = ["localstack"]
  type        = "service"

  group "runtime" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "${hostname}"
    }

    volume "data" {
      type            = "host"
      source          = "hermes_runtime_data"
      access_mode     = "single-node-writer"
      attachment_mode = "file-system"
    }

    network {
      # The sandbox cannot reach the LAN resolver.
      dns {
        servers = ["1.1.1.1", "9.9.9.9"]
      }
      port "ssh" {
        static = 2222
        to     = 2222
      }
    }

    # `delay`: a command that uses up the memory must not end the job.
    restart {
      attempts = 5
      interval = "5m"
      delay    = "2s"
      mode     = "delay"
    }

    service {
      name    = "hermes-runtime"
      port    = "ssh"
      address = "${host}"

      check {
        type     = "tcp"
        port     = "ssh"
        interval = "15s"
        timeout  = "5s"
      }
    }

    # Nomad creates the volume owned by root, and sshd's task has no CAP_CHOWN.
    task "own-data" {
      driver = "podman"

      lifecycle {
        hook = "prestart"
      }

      volume_mount {
        volume      = "data"
        destination = "/opt/data"
      }

      config {
        image   = "ghcr.io/jasperhg90/hermes-runtime:${version}"
        command = "chown"
        args    = ["10000:10000", "/opt/data"]
      }

      resources {
        cpu    = 50
        memory = 32
      }
    }

    task "sshd" {
      driver = "podman"

      # For the template below only. No token inside the sandbox.
      vault {
        env          = false
        disable_file = true
      }

      volume_mount {
        volume      = "data"
        destination = "/opt/data"
      }

      env {
        OV_PROXY = "${ov_proxy}"
      }

      config {
        # The node's second Podman socket, whose default runtime is gVisor and
        # whose default network is the fenced `sandbox` bridge.
        socket       = "gvisor"
        image        = "ghcr.io/jasperhg90/hermes-runtime:${version}"
        network_mode = "bridge"
        ports        = ["ssh"]

        # gVisor can crash on reaching this, so keep it far above normal use.
        pids_limit = 4096
        # RAM plus swap, so it equals `memory_max`. Unset, Podman adds as much
        # swap as RAM.
        memory_swap = "3072m"

        cap_drop = ["ALL"]
        # sshd needs the first three to change user and chroot its pre-login
        # child. start.sh needs FOWNER to close Nomad's task folders.
        cap_add      = ["SETUID", "SETGID", "SYS_CHROOT", "FOWNER"]
        security_opt = ["no-new-privileges"]

        volumes = [
          "secrets/host_key:/etc/sandbox/host_key:ro",
          "local/authorized_keys:/etc/sandbox/authorized_keys:ro",
        ]
      }

      template {
        data        = <<EOF
{{- with secret "${ssh_secret}" }}{{ .Data.data.host_key }}{{ end }}
EOF
        destination = "secrets/host_key"
        perms       = "0600"
      }

      template {
        data        = <<EOF
${authorized_keys}
EOF
        destination = "local/authorized_keys"
        perms       = "0644"
      }

      # `memory` is what the scheduler sets aside and `memory_max` the cap. The
      # cap needs memory oversubscription on at the Nomad server
      # (nomad_scheduler_config, infrastructure root).
      resources {
        cpu        = 6000
        memory     = 896
        memory_max = 3072
      }
    }
  }
}
