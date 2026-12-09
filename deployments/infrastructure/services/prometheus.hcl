job "prometheus" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "prometheus" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "ubuntu"
    }

    network {
      port "http" {
        static = 9090
      }
    }

    volume "prometheus_data" {
      type            = "host"
      source          = "prometheus_data"
      access_mode     = "single-node-writer"
      attachment_mode = "file-system"
    }

    task "prometheus" {
      driver = "podman"
      user   = "root"

      service {
        name = "prometheus"
        port = "http"
        tags = ["http", "monitoring"]

        check {
          name     = "prometheus ready"
          type     = "http"
          port     = "http"
          path     = "/-/ready"
          method   = "GET"
          interval = "10s"
          timeout  = "3s"
        }
      }

      config {
        image = "docker.io/prom/prometheus:v3.2.1"
        args = [
          "--config.file=/local/prometheus.yml",
          "--storage.tsdb.path=/prometheus",
          "--storage.tsdb.retention.time=30d",
          "--web.enable-lifecycle",
          "--web.enable-admin-api",
        ]
        ports        = ["http"]
        network_mode = "host"
      }

      volume_mount {
        volume      = "prometheus_data"
        destination = "/prometheus"
      }

      # Reads the synced bifrost admin creds (default/prometheus/bifrost-admin)
      # for the dedicated bifrost /metrics scrape job's basic_auth, and the
      # OpenObserve token (default/prometheus/openobserve) for remote_write.
      vault {}

      template {
        data = <<-EOF
        global:
          scrape_interval:     30s
          evaluation_interval: 30s
          external_labels:
            cluster: localstack

        # OpenObserve gets only the metrics its dashboards and alerts query:
        # each name is a stream there, and all of them would not fit its memory
        # limit. The names are in Prometheus's case, because OpenObserve
        # lowercases them only after this rule runs.
        # test_openobserve_dashboards.py keeps this list equal to the names the
        # dashboards and alerts query. Metadata skips that rule and makes an
        # empty stream per metric, so it is not sent.
        # The keep matches "name;job": ".*" keeps a name from every job, and
        # a name every service exports is kept only for the job its panels
        # chart. The drop thins the two widest histograms to +Inf and six
        # bounds, so the whole set stays under 3,000 series (ADR 0048). RE2
        # has no negative lookahead, so the drop lists the bounds it removes.
        remote_write:
          - url: http://192.168.2.29:5080/api/default/prometheus/api/v1/write
            metadata_config:
              send: false
            basic_auth:
              username: prometheus
              password_file: /secrets/openobserve_token
            write_relabel_configs:
              - source_labels: [__name__, job]
                regex: "(up|node_cpu_seconds_total|node_memory_MemAvailable_bytes|node_memory_MemTotal_bytes|node_filesystem_avail_bytes|node_filesystem_size_bytes|nomad_client_allocations_running|nomad_client_allocations_pending|nomad_client_allocations_blocked|nomad_client_allocations_migrating|nomad_client_allocations_terminal|nomad_client_allocs_memory_rss|nomad_client_allocs_cpu_total_percent|nomad_client_allocs_restart|nomad_client_allocs_oom_killed|nomad_nomad_blocked_evals_total_blocked|nomad_nomad_broker_total_waiting|SeaweedFS_volumeServer_disk_error_status|SeaweedFS_volumeServer_volumes|SeaweedFS_s3_bucket_size_bytes|SeaweedFS_s3_bucket_object_count|SeaweedFS_s3_in_flight_requests|SeaweedFS_s3_request_total|SeaweedFS_s3_request_seconds_bucket|SeaweedFS_s3_bucket_traffic_received_bytes_total|SeaweedFS_s3_bucket_traffic_sent_bytes_total|bifrost_upstream_requests_total|bifrost_success_requests_total|bifrost_error_requests_total|bifrost_active_requests|bifrost_upstream_latency_seconds_bucket|bifrost_provider_key_up|bifrost_input_tokens_total|bifrost_output_tokens_total|embark_cache_decisions_total|embark_coalescing_decisions_total|haproxy_frontend_http_requests_total|haproxy_frontend_current_sessions|haproxy_backend_http_responses_total|haproxy_backend_status|haproxy_frontend_http_responses_total|gnatsd_varz_connections|gnatsd_varz_slow_consumers|gnatsd_varz_in_msgs|gnatsd_varz_out_msgs|jetstream_consumer_num_pending|jetstream_stream_total_messages|jetstream_stream_total_bytes|node_load1|node_disk_read_bytes_total|node_disk_written_bytes_total|node_network_receive_bytes_total|node_network_transmit_bytes_total|openviking_service_readiness|openviking_storage_readiness|openviking_retrieval_backend_readiness|openviking_model_provider_readiness|openviking_http_requests_total|openviking_http_inflight_requests|openviking_queue_pending|openviking_queue_in_progress|driftwatch_recall|driftwatch_reference_cosine_mean|driftwatch_last_success_timestamp_seconds|driftwatch_mrr|driftwatch_runs_total|driftwatch_embedding_norm_stddev|driftwatch_neighbor_overlap|haproxy_process_start_time_seconds|nomad_client_allocs_memory_max_usage|zo_ingest_records|zo_ingest_errors|openviking_retrieval_requests_total|openviking_retrieval_zero_result_total|openviking_retrieval_rerank_fallback_total|openviking_retrieval_rerank_used_total|openviking_vector_scanned_total);.*|(http_requests_total|http_request_duration_seconds_bucket);embark|(pg_up|pg_stat_activity_count|pg_settings_max_connections|pg_stat_database_blks_hit|pg_stat_database_blks_read|pg_stat_database_deadlocks|pg_stat_database_xact_commit|pg_stat_database_xact_rollback|pg_database_size_bytes|pg_stat_activity_max_tx_duration);postgres"
                action: keep
              - source_labels: [__name__, le]
                regex: "bifrost_upstream_latency_seconds_bucket;(0[.]005|0[.]01|0[.]025|0[.]05|0[.]25|15[.]0|30[.]0|45[.]0|60[.]0|90[.]0|120[.]0|180[.]0|300[.]0|600[.]0|900[.]0)|SeaweedFS_s3_request_seconds_bucket;(0[.]0001|0[.]0002|0[.]0004|0[.]0008|0[.]0016|0[.]0032|0[.]0064|0[.]0128|0[.]0256|0[.]0512|0[.]2048|1[.]6384|26[.]2144|52[.]4288|104[.]8576|209[.]7152|419[.]4304|838[.]8608)"
                action: drop

        scrape_configs:
          - job_name: prometheus
            static_configs:
              - targets: ["192.168.2.47:9090"]

          - job_name: nomad
            metrics_path: /v1/metrics
            params:
              format: ["prometheus"]
            static_configs:
              - targets: ["192.168.2.30:4646"]
                labels: {node: firebat}
              - targets: ["192.168.2.29:4646"]
                labels: {node: orangepi4a}
              - targets: ["192.168.2.46:4646"]
                labels: {node: jetson-orin-nano}
              - targets: ["192.168.2.47:4646"]
                labels: {node: ubuntu}
              - targets: ["192.168.2.50:4646"]
                labels: {node: radxa-dragon-q6a}
            relabel_configs:
              - source_labels: [node]
                target_label: instance

          - job_name: consul
            metrics_path: /v1/agent/metrics
            params:
              format: ["prometheus"]
            static_configs:
              - targets: ["192.168.2.30:8500"]

          - job_name: haproxy
            static_configs:
              - targets: ["192.168.2.30:8404"]

          - job_name: postgres
            static_configs:
              - targets: ["192.168.2.30:9187"]

          - job_name: seaweedfs
            static_configs:
              - targets: ["192.168.2.29:9327"]

          - job_name: tempo
            static_configs:
              - targets: ["192.168.2.47:3200"]

          # OpenObserve serves /metrics outside its auth, beside /healthz.
          # The firewall already admits ubuntu on 5080, as an Alloy node.
          - job_name: openobserve
            metrics_path: /metrics
            static_configs:
              - targets: ["192.168.2.29:5080"]

          # Bifrost /metrics requires basic_auth now that governance.auth_config
          # is enabled (whitelisting /metrics is not supported). Creds come from
          # the synced copy at default/prometheus/bifrost-admin. Not scraped via
          # the shared consul_services job because that job cannot carry
          # per-target basic_auth, and the bifrost service is no longer tagged
          # "prometheus".
          - job_name: bifrost
            metrics_path: /metrics
            basic_auth:
              username: "{{ with secret "${bifrost_admin_secret}" }}{{ .Data.data.username }}{{ end }}"
              password: "{{ with secret "${bifrost_admin_secret}" }}{{ .Data.data.password }}{{ end }}"
            static_configs:
              - targets: ["192.168.2.50:8080"]

          # OpenViking, scraped on its own port rather than through the
          # oauth2-proxy edge, which would answer a browser sign-in. No
          # basic_auth and no API key: /metrics is the one OpenViking route
          # with no auth dependency at all, so it needs no credential here —
          # and, for the same reason, anything on the LAN can read it while
          # 1933 is open LAN-wide (see local.firewall_rules.openviking).
          - job_name: openviking
            metrics_path: /metrics
            static_configs:
              - targets: ["192.168.2.50:1933"]

          # Per-node node-exporter targets (system job, one per host).
          # Relabel rewrites `instance` from "<ip>:9100" → "<hostname>" so
          # series are identified by hostname everywhere.
          - job_name: node
            static_configs:
              - targets: ["192.168.2.30:9100"]
                labels: {node: firebat}
              - targets: ["192.168.2.29:9100"]
                labels: {node: orangepi4a}
              - targets: ["192.168.2.46:9100"]
                labels: {node: jetson-orin-nano}
              - targets: ["192.168.2.47:9100"]
                labels: {node: ubuntu}
              - targets: ["192.168.2.50:9100"]
                labels: {node: radxa-dragon-q6a}
            relabel_configs:
              - source_labels: [node]
                target_label: instance

          # Auto-discover any service tagged "prometheus" in Consul
          - job_name: consul_services
            consul_sd_configs:
              - server: "${consul_address}"
            relabel_configs:
              - source_labels: [__meta_consul_tags]
                regex: ".*,prometheus,.*"
                action: keep
              - source_labels: [__meta_consul_service]
                target_label: job
              - source_labels: [__meta_consul_node]
                target_label: instance
              - source_labels: [__meta_consul_service_metadata_metrics_path]
                regex: "(.+)"
                target_label: __metrics_path__
        EOF

        destination   = "local/prometheus.yml"
        change_mode   = "signal"
        change_signal = "SIGHUP"
      }

      # OpenObserve's ingest-only token, in secrets/ where `nomad alloc fs`
      # cannot read it. One line, so no trailing newline joins the password.
      template {
        data          = "{{ with secret \"${openobserve_token_secret}\" }}{{ .Data.data.token }}{{ end }}"
        destination   = "secrets/openobserve_token"
        change_mode   = "signal"
        change_signal = "SIGHUP"
      }

      resources {
        cpu    = 1000
        memory = 1024
      }
    }
  }
}
