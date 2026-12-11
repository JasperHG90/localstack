---
description: Why Prometheus has no route through the edge proxy, and what that costs.
stale_after: 2027-01-19
sources:
  - resource: deployments/infrastructure/services/haproxy.hcl
  - resource: deployments/infrastructure/services/alloy.hcl
---

# Why monitoring is not behind the edge

Prometheus serves its query API with no authentication, and it is not routed
through the edge proxy. Who may reach it is in
the [monitoring stack reference](../reference/monitoring.md). Loki, which was
in the same position, was removed on 2026-12-11.

Narrowing the firewall alone would not have made these services private.
HAProxy has to be on the allow-list for any hostname it proxies, so a routed
`prometheus.lab.orangecluster.nl` would have fetched metrics for anyone who
asked it, over a publicly-trusted certificate, with no password. The
`prometheus` and `loki` backends had no `http-request auth` line. The one
backend that did carry one was `phoenix`, and it went with the phoenix job.

The ACLs and backends were removed rather than given a password. Nothing
needed them: Alloy pushes directly and Prometheus remote-writes to
OpenObserve, so the only consumer of those routes was a human typing the URL.
Adding authentication would have protected a door with nothing behind it.

The cost is Prometheus's own web UI. Reach it with an SSH tunnel when you
need it, as
[How to reach Prometheus directly](../how-to/reach-prometheus-directly.md)
shows.
