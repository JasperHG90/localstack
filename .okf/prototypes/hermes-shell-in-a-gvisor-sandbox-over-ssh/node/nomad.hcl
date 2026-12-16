plugin_dir = "/opt/plugins"
plugin "nomad-driver-podman" {
  config {
    socket {
      name        = "default"
      socket_path = "unix:///run/podman/podman.sock"
    }
    socket {
      name        = "gvisor"
      socket_path = "unix:///run/podman-gvisor/podman.sock"
    }
    volumes { enabled = true }
  }
}

# -dev picks loopback, which Hermes in another container cannot reach.
client { network_interface = "eth0" }
