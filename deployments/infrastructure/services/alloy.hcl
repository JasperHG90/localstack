job "alloy" {
  datacenters = ["localstack"]
  type        = "system"
  namespace   = "default"

  group "alloy" {
    network {
      port "http" {
        static = 12345
      }

      # OTLP ingest, NOT on 4317/4318. Those are taken on two nodes already --
      # tempo binds them on rpi5 and phoenix on orangepi4a -- and this is a
      # system job, so claiming them would fail placement on exactly those two
      # nodes and silently stop shipping their logs. Declared static so Nomad
      # keeps enforcing that, rather than leaving two jobs to race for a bind.
      port "otlp_grpc" {
        static = 4319
      }

      port "otlp_http" {
        static = 4320
      }
    }

    volume "alloy_data" {
      type            = "host"
      source          = "alloy_data"
      access_mode     = "single-node-writer"
      attachment_mode = "file-system"
    }

    task "alloy" {
      driver = "podman"

      vault {}

      volume_mount {
        volume      = "alloy_data"
        destination = "/var/lib/alloy"
      }

      service {
        name = "alloy"
        port = "http"
        tags = ["monitoring"]

        check {
          name     = "alloy ready"
          type     = "http"
          port     = "http"
          path     = "/-/ready"
          method   = "GET"
          interval = "30s"
          timeout  = "3s"
        }
      }

      # Under the default mode = "fail", OOM kills during a backend outage
      # would fail the alloc, and a system job's failed alloc stays down on
      # that node until the job changes again.
      restart {
        attempts = 2
        interval = "30m"
        delay    = "15s"
        mode     = "delay"
      }

      # Holds the Go runtime under the 108 MB limit below, above every
      # node's measured next-GC target (85 MiB at most, 2026-12-11).
      env {
        GOMEMLIMIT = "92MiB"
      }

      config {
        image = "docker.io/grafana/alloy:v1.19.2"
        args = [
          "run",
          "--server.http.listen-addr=0.0.0.0:12345",
          # Positions live on the node's alloy_data host volume, which outlives
          # the allocation. In the alloc dir, every re-registration started
          # with no positions and re-shipped every file and 12h of journald.
          "--storage.path=/var/lib/alloy",
          "--disable-reporting",
          # loki.enrich, which adds nomad_job, is experimental in v1.19.2 and
          # does not load without this.
          "--stability.level=experimental",
          "/local/config.alloy",
        ]
        ports        = ["http", "otlp_grpc", "otlp_http"]
        network_mode = "host"
        volumes = [
          "/var/log:/var/log:ro",
          "/run/log/journal:/run/log/journal:ro",
          "/etc/machine-id:/etc/machine-id:ro",
          "/opt/nomad/data/alloc:/nomad/alloc:ro,rslave",
        ]
      }

      template {
        data = <<-EOF
        logging {
          level  = "info"
          format = "logfmt"
        }

        loki.write "default" {
          endpoint {
            url = "http://192.168.2.47:3100/loki/api/v1/push"
          }
        }

        // ---- journald ----
        // forward_to is empty on purpose: this component exists only to
        // export `rules`, which loki.source.journal consumes.
        loki.relabel "journal" {
          forward_to = []

          rule {
            source_labels = ["__journal__systemd_unit"]
            target_label  = "unit"
          }

          rule {
            source_labels = ["__journal__hostname"]
            target_label  = "nodename"
          }

          rule {
            source_labels = ["__journal_priority_keyword"]
            target_label  = "level"
          }
        }

        // max_age bounds the replay when the cursor is lost: OpenObserve
        // drops records older than 5 hours inside an HTTP 200, unlogged.
        loki.source.journal "journal" {
          path          = "/run/log/journal"
          max_age       = "1h"
          relabel_rules = loki.relabel.journal.rules
          labels = {
            job  = "journald",
            host = "{{ env "node.unique.name" }}",
          }
          forward_to = [loki.write.default.receiver, otelcol.receiver.loki.journal.receiver]
        }

        // ---- Nomad task logs ----
        local.file_match "nomad_alloc" {
          path_targets = [{
            __path__ = "/nomad/alloc/*/alloc/logs/*.std*.[0-9]*",
            job      = "nomad",
            host     = "{{ env "node.unique.name" }}",
          }]
        }

        // Promtail pulled alloc_id/task/stream out of the filename with
        // pipeline_stages. Alloy has no `filename` source for stage.regex, so
        // the same three labels come off __path__ at discovery time instead.
        // Relabel regexes are fully anchored, so each rule spells out the whole
        // path and captures one field.
        discovery.relabel "nomad_alloc" {
          targets = local.file_match.nomad_alloc.targets

          rule {
            source_labels = ["__path__"]
            regex         = "/nomad/alloc/([^/]+)/alloc/logs/[^.]+\\.std(?:out|err)\\.[0-9]+"
            target_label  = "alloc_id"
            replacement   = "$1"
          }

          rule {
            source_labels = ["__path__"]
            regex         = "/nomad/alloc/[^/]+/alloc/logs/([^.]+)\\.std(?:out|err)\\.[0-9]+"
            target_label  = "task"
            replacement   = "$1"
          }

          rule {
            source_labels = ["__path__"]
            regex         = "/nomad/alloc/[^/]+/alloc/logs/[^.]+\\.(std(?:out|err))\\.[0-9]+"
            target_label  = "stream"
            replacement   = "$1"
          }
        }

        loki.source.file "nomad_alloc" {
          targets    = discovery.relabel.nomad_alloc.output
          forward_to = [loki.enrich.nomad_job.receiver]
        }

        // nomad_job is added after the source, never on the file targets
        // above: Alloy keys read positions by path plus target labels, so a
        // new target label replays the whole file. The nomad-allocs task
        // writes this node's allocs and their jobs to the file below.
        discovery.file "nomad_allocs" {
          files            = ["/alloc/nomad_allocs.json"]
          refresh_interval = "15s"
        }

        // Passes every line on, matched or not. A line of an alloc not yet in
        // the file, or read just after Alloy starts, ships without nomad_job.
        loki.enrich "nomad_job" {
          targets            = discovery.file.nomad_allocs.targets
          target_match_label = "alloc_id"
          labels_to_copy     = ["nomad_job"]
          forward_to         = [loki.write.default.receiver, loki.process.nomad_trace_id.receiver]
        }

        // Lifts a JSON line's top-level trace_id into a label, which the
        // receiver turns into a column OpenObserve links to its trace. Only
        // the OpenObserve leg: a trace id per line is too many Loki labels.
        // A line that is not JSON, or has no trace_id, passes unchanged.
        loki.process "nomad_trace_id" {
          stage.json {
            expressions = { trace_id = "" }
          }

          stage.labels {
            values = { trace_id = "" }
          }

          forward_to = [otelcol.receiver.loki.nomad.receiver]
        }

        // ---- OTLP traces ----
        // Bound to loopback on purpose. A workload traces to 127.0.0.1 and
        // never learns where Tempo lives, so moving or replacing the trace
        // backend is a change here rather than a redeploy of every producer.
        // Loopback also means no firewall rule: nothing off-node can reach it.
        otelcol.receiver.otlp "default" {
          grpc {
            endpoint = "127.0.0.1:4319"
          }

          http {
            endpoint = "127.0.0.1:4320"
          }

          output {
            traces = [otelcol.processor.batch.default.input]
          }
        }

        otelcol.processor.batch "default" {
          output {
            traces = [otelcol.exporter.otlp.tempo.input, otelcol.processor.transform.openobserve.input]
          }
        }

        // OpenObserve counts a span as an LLM call when it carries any gen_ai
        // key, and Bifrost sends two per call: the root SERVER span and the
        // CLIENT chat span, which alone holds the agent, tokens and cost. So
        // strip those keys from the root, but first copy its session.id
        // (Claude Code's) into the key Sessions groups on, unless the chat
        // span already carries a session. A policy refusal makes no chat
        // span, so its root stays.
        //
        // Database spans name firebat's Postgres by the DSN's address,
        // 192.168.2.30, and OpenObserve's Databases page matches its host
        // panels on that name against host.name, which is firebat. So rename
        // the peer to firebat, the name otel-postgres also gives the instance
        // (spike:openobserve-databases-metrics/1). psycopg sets net.peer.name
        // and no server.address. Tempo keeps the raw spans.
        otelcol.processor.transform "openobserve" {
          error_mode = "ignore"

          trace_statements {
            context = "span"
            statements = [
              `set(attributes["gen_ai.conversation.id"], attributes["session.id"]) where resource.attributes["service.name"] == "bifrost" and kind == SPAN_KIND_SERVER and attributes["session.id"] != nil and attributes["gen_ai.conversation.id"] == nil and attributes["traceloop.association.properties.session_id"] == nil`,
              `delete_matching_keys(attributes, "^(gen_ai\\.(operation|provider|request|response|usage|input|output|system|agent|prompt|completion|tool)|llm\\.|input|output)") where resource.attributes["service.name"] == "bifrost" and kind == SPAN_KIND_SERVER and not IsMatch(attributes["bifrost.error.type"], "^policy_")`,
              `set(attributes["net.peer.name"], "firebat") where kind == SPAN_KIND_CLIENT and attributes["db.system"] != nil and attributes["net.peer.name"] == "192.168.2.30"`,
              `set(attributes["server.address"], "firebat") where kind == SPAN_KIND_CLIENT and attributes["db.system"] != nil and attributes["server.address"] == "192.168.2.30"`,
            ]
          }

          output {
            traces = [otelcol.exporter.otlphttp.openobserve.input]
          }
        }

        otelcol.exporter.otlp "tempo" {
          client {
            endpoint = "192.168.2.47:4317"

            // Tempo's OTLP listener is plaintext gRPC on the LAN, the same
            // shape as the Loki push above.
            tls {
              insecure = true
            }
          }
        }

        // An ingest-only OpenObserve token. OpenObserve ignores the
        // username. Until the applications root mints the token the file
        // holds a placeholder, OpenObserve answers 401, and only this leg
        // drops its batches.
        local.file "openobserve_token" {
          filename  = "/secrets/openobserve_token"
          is_secret = true
        }

        otelcol.auth.basic "openobserve" {
          username = "alloy"
          password = local.file.openobserve_token.content
        }

        // The exporter appends /v1/traces.
        otelcol.exporter.otlphttp "openobserve" {
          client {
            endpoint = "http://192.168.2.29:5080/api/default"
            auth     = otelcol.auth.basic.openobserve.handler
          }
        }

        // ---- logs to OpenObserve ----
        // One stream per source, never per job or node: each stream costs
        // OpenObserve memory, and labels become columns, which cost none.
        // The exporter appends /v1/logs. Retry and queue ride out a 10-minute
        // OpenObserve outage; the queue counts batches, one per 5 seconds.

        otelcol.receiver.loki "nomad" {
          output {
            logs = [otelcol.processor.batch.nomad.input]
          }
        }

        otelcol.processor.batch "nomad" {
          timeout             = "5s"
          send_batch_max_size = 2000

          output {
            logs = [otelcol.exporter.otlphttp.nomad.input]
          }
        }

        otelcol.exporter.otlphttp "nomad" {
          client {
            endpoint = "http://192.168.2.29:5080/api/default"
            auth     = otelcol.auth.basic.openobserve.handler
            headers  = { "stream-name" = "nomad" }
          }

          retry_on_failure {
            max_elapsed_time = "15m"
          }

          sending_queue {
            queue_size = 1000
          }
        }

        otelcol.receiver.loki "journal" {
          output {
            logs = [otelcol.processor.batch.journal.input]
          }
        }

        otelcol.processor.batch "journal" {
          timeout             = "5s"
          send_batch_max_size = 2000

          output {
            logs = [otelcol.exporter.otlphttp.journal.input]
          }
        }

        otelcol.exporter.otlphttp "journal" {
          client {
            endpoint = "http://192.168.2.29:5080/api/default"
            auth     = otelcol.auth.basic.openobserve.handler
            headers  = { "stream-name" = "journal" }
          }

          retry_on_failure {
            max_elapsed_time = "15m"
          }

          sending_queue {
            queue_size = 1000
          }
        }
        EOF

        destination = "local/config.alloy"
      }

      # The token goes to secrets/, not local/, which `nomad alloc fs` can
      # read. One line, so no trailing newline joins the Basic auth password.
      template {
        data        = "{{ with secret \"${openobserve_token_secret}\" }}{{ .Data.data.token }}{{ end }}"
        destination = "secrets/openobserve_token"
        change_mode = "restart"
      }

      # The job reserves 128 MB, matching what Promtail ran on for the same
      # two log sources: this is a system job, so the reservation has to fit
      # the tightest node. orangepi4a and ubuntu have no memory left, and a
      # system job that cannot place there silently stops shipping that
      # node's logs. So nomad-allocs' 20 MB and 20 MHz come out of Alloy's
      # share. Memory oversubscription is off, so this is a hard limit.
      resources {
        cpu    = 180
        memory = 108
      }
    }

    # Lists this node's allocations through the Nomad Task API with the task's
    # workload identity, and writes them as file-SD targets with alloc_id and
    # nomad_job for Alloy's discovery.file. nomad_acl_policy.alloy_nomad_allocs
    # grants it read-job and nothing else. The container runtime is not asked:
    # podman 3.4.4 reports no network for host-network containers, so Alloy's
    # discovery.docker finds none of them.
    task "nomad-allocs" {
      driver = "podman"

      # poststart: Alloy does not wait for it. restart mode delay: a poller
      # that keeps crashing waits and retries instead of failing the alloc,
      # which would stop Alloy on this node. A failed image pull fails the
      # alloc whatever this says, so pull the image on every node first.
      lifecycle {
        hook    = "poststart"
        sidecar = true
      }

      restart {
        attempts = 3
        interval = "5m"
        delay    = "15s"
        mode     = "delay"
      }

      identity {
        env = true
      }

      env {
        NODE_ID      = "$${node.unique.id}"
        TARGETS_FILE = "/alloc/nomad_allocs.json"
      }

      config {
        image      = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
        entrypoint = ["python3"]
        args       = ["/local/nomad_alloc_targets.py"]
      }

      template {
        left_delimiter  = "<<<<"
        right_delimiter = ">>>>"
        destination     = "local/nomad_alloc_targets.py"
        data            = <<EOSCRIPT
${nomad_alloc_targets_script}
EOSCRIPT
      }

      # Peaked at 14 MiB for five times jetson's allocations (2026-12-11).
      resources {
        cpu    = 20
        memory = 20
      }
    }
  }
}
