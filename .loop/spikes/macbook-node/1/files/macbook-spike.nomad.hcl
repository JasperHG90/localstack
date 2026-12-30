job "macbook-spike" {
  datacenters = ["localstack"]
  node_pool   = "macbook"
  type        = "batch"
  group "native" {
    restart { attempts = 0 }
    reschedule { attempts = 0 }
    task "vault" {
      driver = "raw_exec"
      vault {}
      template {
        data        = "{{ with secret \"auth/token/lookup-self\" }}vault says: {{ .Data.display_name }}{{ end }}\n"
        destination = "secrets/who"
      }
      config {
        command = "/bin/bash"
        args    = ["-c", "id -un; cat secrets/who"]
      }
    }
    dynamic "task" {
      for_each = ["disclaim-calendar", "disclaim-reminders"]
      labels   = [task.value]
      content {
        driver = "raw_exec"
        config {
          command = "/Users/localstack/ektest/ektest"
          args    = split("-", task.value)
        }
        resources {
          cpu    = 100
          memory = 64
        }
      }
    }
  }
  group "automation" {
    restart { attempts = 0 }
    reschedule { attempts = 0 }
    dynamic "task" {
      for_each = { mail = "count of accounts", notes = "count of folders" }
      labels   = [task.key]
      content {
        driver = "raw_exec"
        config {
          command = "/usr/bin/perl"
          args    = ["-e", "alarm 30; exec @ARGV", "osascript", "-e", "tell application \"${task.key}\" to ${task.value}"]
        }
        resources {
          cpu    = 50
          memory = 64
        }
      }
    }
  }
  group "container" {
    restart { attempts = 0 }
    reschedule { attempts = 0 }
    task "gvisor" {
      driver = "docker"
      config {
        image   = "docker.io/library/python:3.13-slim"
        command = "bash"
        args    = ["-c", "dmesg | head -2; ls -d /local /secrets /alloc; ls /Users 2>&1; echo '${base64encode("x")}' >/dev/null; (timeout 4 bash -c '</dev/tcp/192.168.2.30/8200') 2>/dev/null && echo LAN open || echo LAN blocked"]
      }
      resources {
        cpu    = 200
        memory = 128
      }
    }
  }
}
