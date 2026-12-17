# Loaded after nomad.hcl, whose podman plugin block this one replaces. To take
# the sandbox socket away, delete this file and restart nomad.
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

    extra_labels = ["job_name", "task_group_name", "task_name", "namespace", "node_name"]

    volumes {
      enabled      = true
      selinuxlabel = "z"
    }
  }
}
