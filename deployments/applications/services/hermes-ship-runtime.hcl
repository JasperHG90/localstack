# The sandbox in which Hermes builds an issue (ADR 0088). Strangers write issues, so it has
# neither the files of hermes-runtime nor a way to OpenViking. The rest is the same.
job "hermes-ship-runtime" {
  datacenters = ["localstack"]
  type        = "service"
  node_pool   = "macbook"

  group "runtime" {
    network {
      # No dns block: Nomad would mount a resolv.conf from the Mac, which the VM cannot see.
      # Docker in the VM names the resolvers (macos_node, sandbox.yaml.j2).
      port "ssh" {
        static = 2223
        to     = 2222
        # The Mac itself is the only caller.
        host_network = "loopback"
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
      name     = "hermes-ship-runtime"
      port     = "ssh"
      provider = "nomad"

      check {
        type     = "tcp"
        port     = "ssh"
        interval = "15s"
        timeout  = "5s"
      }
    }

    task "sshd" {
      driver = "docker"

      # For the template below only. No token inside the sandbox.
      vault {
        env          = false
        disable_file = true
      }

      env {
        GIT_PUSH_PROXY = "${git_push_proxy}"
      }

      config {
        image = "ghcr.io/jasperhg90/hermes-runtime:${version}"
        ports = ["ssh"]

        # Its own firewall rules hang on this network (macos_node, sandbox.yaml.j2).
        network_mode = "ship"
        # Docker's own resolver on such a network does not answer under gVisor.
        command = "/bin/sh"
        args    = ["-c", "echo nameserver 1.1.1.1 > /etc/resolv.conf && exec /usr/local/bin/start.sh"]

        # gVisor can crash on reaching this, so keep it far above normal use.
        pids_limit = 4096
        cap_drop   = ["ALL"]
        # sshd needs the first three to change user and chroot its pre-login
        # child. start.sh needs FOWNER to close Nomad's task folders.
        cap_add      = ["SETUID", "SETGID", "SYS_CHROOT", "FOWNER"]
        security_opt = ["no-new-privileges"]

        # Docker keeps it in the VM, so rebuilding the VM deletes it.
        mount {
          type   = "volume"
          source = "hermes_ship_data"
          target = "/opt/data"
        }
      }

      # The VM has none of the Mac's files, so the keys cannot be mounted. start.sh writes
      # them to files and drops the variables.
      template {
        data        = <<EOF
HOST_KEY_B64={{ with secret "${ssh_secret}" }}{{ .Data.data.host_key | base64Encode }}{{ end }}
AUTHORIZED_KEYS_B64=${base64encode("${authorized_keys}\n")}
EOF
        destination = "secrets/keys.env"
        env         = true
      }

      # `memory` is what the scheduler sets aside and `memory_max` the cap. The
      # cap needs memory oversubscription on at the Nomad server
      # (nomad_scheduler_config, infrastructure root).
      resources {
        cpu        = 4000
        memory     = 3072
        memory_max = 6144
      }
    }
  }
}
