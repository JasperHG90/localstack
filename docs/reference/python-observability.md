---
description: How a Python service on the cluster reaches Prometheus and OpenObserve, and the naming conventions that make the links work.
stale_after: 2027-01-19
sources:
  - resource: deployments/infrastructure/services/prometheus.hcl
  - resource: deployments/infrastructure/services/prometheus/prometheus.yml
  - resource: deployments/infrastructure/services/alloy.hcl
  - resource: deployments/applications/openobserve/dashboards
---

# Python service observability

How a Python service deployed on this cluster is wired into Prometheus and
OpenObserve. Assumes the monitoring stack from
[Monitoring stack](monitoring.md) is up.

## Summary

1. Expose `/metrics` on a dedicated port using `prometheus_client`.
2. Register the metrics port as a Nomad service in Consul with the tag
   `prometheus`. Prometheus finds it through Consul service discovery and
   scrapes that service's address and port.
3. Log structured JSON to stdout. Alloy tails Nomad alloc logs, with no per-app
   config.
4. Send traces over OTLP: two environment variables, pointing at the node's
   Alloy on `127.0.0.1:4319`, which forwards them to OpenObserve (see [Sending
   traces](monitoring.md#sending-traces)).
5. View logs and traces in OpenObserve. Metrics reach OpenObserve only once
   their names are on Prometheus's remote-write keep list.

The steps for each are in
[How to expose Python metrics to Prometheus](../how-to/expose-python-metrics-to-prometheus.md),
[How to ship Python logs to OpenObserve](../how-to/ship-python-logs-to-openobserve.md) and
[How to send traces to OpenObserve](../how-to/send-traces-to-openobserve.md).

## OpenObserve

### Querying

- **Metrics:** the `job` label equals the Consul service name
  (`myapp-metrics`), `instance` is the Consul node name. Example:
  `rate(myapp_requests_total{status="500"}[5m])`. OpenObserve holds only the
  metric names on Prometheus's keep list, in lowercase. Any other metric is
  in Prometheus only: query it through the SSH tunnel in
  [How to reach Prometheus directly](../how-to/reach-prometheus-directly.md).
- **Logs:** the Logs page, `nomad` stream. Filter by Nomad task on the `task`
  column.
- **Traces:** the Traces page. Search by service name, or paste a trace ID.
- **Correlation:** a log line's `trace_id` is its own column in
  the `nomad` stream, and the log detail's "View Trace" button opens that
  trace, once you pick the `default` stream beside it.

### Dashboards

A dashboard is a JSON file in `deployments/applications/openobserve/dashboards/`,
pushed on every apply of the applications root. An edit made in the UI lasts
until the next apply. See
[Monitoring stack](monitoring.md#trace-dashboards-and-the-trace-alert).

## Conventions

- Metric port: pick a free static port per app (registry: keep a list on this page if it grows).
- Metrics endpoint always at `/metrics`. Leave the path default. Override it
  only with the `metrics_path` Consul meta if forced.
- Log levels: `DEBUG`/`INFO`/`WARNING`/`ERROR`/`CRITICAL`, uppercase, standard
  Python.
- Trace IDs: if you propagate them, log them under the field name `trace_id`
  so OpenObserve's "View Trace" button works without per-app config.

## See also

- [Monitoring stack](monitoring.md): who can reach each service, and where
  alerts go.
- Prometheus Consul SD: <https://prometheus.io/docs/prometheus/latest/configuration/configuration/#consul_sd_config>
- Alloy components, among them `loki.source.file`, which tails the alloc
  logs: <https://grafana.com/docs/alloy/latest/reference/components/>
