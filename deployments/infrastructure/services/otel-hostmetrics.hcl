job "otel-hostmetrics" {
  datacenters = ["localstack"]
  type        = "system"
  namespace   = "default"

  group "otel-hostmetrics" {
    task "otel-hostmetrics" {
      driver = "podman"

      vault {}

      config {
        # opentelemetry-collector-contrib 0.166.0, pinned by digest alone: the
        # podman driver refuses a reference with both a tag and a digest.
        image        = "ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib@sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f"
        args         = ["--config=/secrets/config.yaml"]
        network_mode = "host"
        volumes      = ["/:/hostfs:ro"]
      }

      # Without GOMEMLIMIT, Go's GC let the collector reach 198 MiB in its first
      # 90 seconds (spike:openobserve-infra-views/6).
      env {
        GOMEMLIMIT = "100MiB"
      }

      # The whole config renders into secrets/, which `nomad alloc fs` cannot
      # read, because it carries the ingest token. The metrics are only the six
      # OpenObserve's Infra > Hosts page reads (spike:openobserve-infra-views/2).
      # Without include_virtual_filesystems the filesystem scraper sends nothing
      # and logs nothing (spike:openobserve-infra-views/4).
      template {
        data        = <<-EOF
        extensions:
          basic_auth/openobserve:
            client_auth:
              username: alloy
              password: '{{ with secret "${openobserve_token_secret}" }}{{ .Data.data.token }}{{ end }}'

        receivers:
          host_metrics:
            root_path: /hostfs
            collection_interval: 30s
            scrapers:
              cpu:
                metrics:
                  system.cpu.time: {enabled: true}
                  system.cpu.utilization: {enabled: false}
                  system.cpu.frequency: {enabled: false}
                  system.cpu.logical.count: {enabled: false}
                  system.cpu.physical.count: {enabled: false}
              load:
                metrics:
                  system.cpu.load_average.1m: {enabled: false}
                  system.cpu.load_average.5m: {enabled: false}
                  system.cpu.load_average.15m: {enabled: true}
              memory:
                metrics:
                  system.memory.usage: {enabled: true}
                  system.memory.utilization: {enabled: true}
                  system.memory.limit: {enabled: false}
                  system.memory.page_size: {enabled: false}
                  system.linux.memory.available: {enabled: false}
                  system.linux.memory.dirty: {enabled: false}
              filesystem:
                include_virtual_filesystems: true
                exclude_mount_points:
                  match_type: regexp
                  mount_points: ["^/run/.+", "^/var/lib/(docker|containers)/.+"]
                exclude_fs_types:
                  match_type: strict
                  fs_types: [autofs, binfmt_misc, bpf, cgroup, cgroup2, configfs, debugfs, devpts,
                             devtmpfs, fusectl, hugetlbfs, iso9660, mqueue, nsfs, proc, procfs, pstore,
                             rpc_pipefs, securityfs, selinuxfs, squashfs, sysfs, tracefs, tmpfs]
                metrics:
                  system.filesystem.usage: {enabled: true}
                  system.filesystem.inodes.usage: {enabled: false}
                  system.filesystem.utilization: {enabled: false}
              network:
                metrics:
                  system.network.io: {enabled: true}
                  system.network.connections: {enabled: false}
                  system.network.dropped: {enabled: false}
                  system.network.errors: {enabled: false}
                  system.network.packets: {enabled: false}
                  system.network.conntrack.count: {enabled: false}
                  system.network.conntrack.max: {enabled: false}

        processors:
          memory_limiter:
            check_interval: 1s
            limit_mib: 100
            spike_limit_mib: 20
          resource/host:
            attributes:
              - {key: host.name, value: '{{ env "node.unique.name" }}', action: upsert}
              - {key: os.type, value: linux, action: upsert}
          batch: {}

        exporters:
          otlp_http/openobserve:
            endpoint: http://192.168.2.29:5080/api/default
            auth:
              authenticator: basic_auth/openobserve

        service:
          extensions: [basic_auth/openobserve]
          telemetry:
            metrics:
              level: none
          pipelines:
            metrics:
              receivers: [host_metrics]
              processors: [memory_limiter, resource/host, batch]
              exporters: [otlp_http/openobserve]
        EOF
        destination = "secrets/config.yaml"
        change_mode = "restart"
      }

      # Memory oversubscription is off on this cluster, so `memory` is the hard
      # cgroup limit. Under 128 MiB the collector peaked at 55 MiB with no OOM
      # kill (spike:openobserve-infra-views/9).
      resources {
        cpu    = 100
        memory = 128
      }
    }
  }
}
