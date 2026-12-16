variable "socket" { default = "gvisor" }
variable "memory" { default = 1024 }
# gVisor can crash when it reaches this, so keep it far above normal use (flood.sh).
variable "pids" { default = 4096 }
variable "host_key" {}
variable "authorized_keys" {}

job "sandbox" {
  type = "service"
  group "sandbox" {
    network {
      # The bridge blocks the gateway, so no aardvark-dns and no lab names.
      dns { servers = ["1.1.1.1", "9.9.9.9"] }
      port "ssh" {
        static = 2222
        to     = 2222
      }
    }
    restart {
      attempts = 5
      interval = "5m"
      delay    = "2s"
      mode     = "delay"
    }
    task "sshd" {
      driver = "podman"
      config {
        socket       = var.socket
        image        = "docker.io/library/spike-sandbox:latest"
        network_mode = "bridge"
        ports        = ["ssh"]
        pids_limit   = var.pids
        # RAM plus swap. Unset, Podman adds as much swap as RAM.
        memory_swap = "${var.memory}m"
        cap_drop    = ["ALL"]
        # sshd needs these to change user and chroot its pre-auth child.
        cap_add      = ["SETUID", "SETGID", "SYS_CHROOT"]
        security_opt = ["no-new-privileges"]
        volumes = [
          "secrets/host_key:/etc/sandbox/host_key:ro",
          "local/authorized_keys:/etc/sandbox/authorized_keys:ro",
        ]
      }
      template {
        data        = var.host_key
        destination = "secrets/host_key"
        perms       = "0600"
      }
      template {
        data        = var.authorized_keys
        destination = "local/authorized_keys"
        perms       = "0644"
      }
      resources {
        cpu    = 2000
        memory = var.memory
      }
    }
  }
}
