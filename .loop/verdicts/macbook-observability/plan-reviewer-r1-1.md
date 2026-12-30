---
type: verdict
title: 'Verdict: macbook-observability plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of macbook-observability: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T20:08:46+00:00'
slug: macbook-observability
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, but as written nothing except the Prometheus scrape would arrive: OpenObserve's firewall drops the Mac. Two smaller corrections go with it, to the touches and to the claim that the dashboards need no change. The plan needs a revision, not a rethink, and not a split.

## Checked

- R1: the spike's README, stdout, stderr and script. The three programs run and the metric names are as the plan says. The spike never sent anything to OpenObserve, which is why it missed p1.
- From the Mac, read-only: `curl` to 192.168.2.29:5080 times out, while port 22 on that same host and Vault on 192.168.2.30:8200 answer. `ufw status` on 192.168.2.29 lists five addresses for 5080, without 192.168.2.32.
- From ubuntu, the Mac's 4646 metrics answer 200.
- pf rules loaded on the Mac, and the templates in `bootstrap/roles/macos_hermes`. The macOS application firewall is off.
- Every PromQL and SQL query in the node, cluster, logs, Nomad and services dashboards, and the four node alerts. Apart from p3, they accept the Mac's labels, provided the recording rules keep `job` and `instance`.
- ADR 0048: the Mac adds roughly 140 kept series (an estimate from the spike's metrics and the Mac's Nomad metrics) to the 2,427 that `hermes-down-alert` expects, so the set stays under 3,000. Both memory names are already in the keep rule.
- ADR 0044 and 0053: the token copy and a new Nomad ACL policy fit the listed files. Nomad already makes `api.sock` for native tasks on the Mac.

## Findings

- **p1**: `local.firewall_rules.openobserve` in `deployments/applications/services.tf` must admit 192.168.2.32 to 5080. Its own comment says a missing node loses its logs silently. `test_firewall_admits_5080_from_every_alloy_node` in `cli/tests/test_openobserve.py` requires the exact set, so `NODES` there changes too. Say it in the Firewall bullet and add the file to the touches of O1, O2 and O3, since each sends to 5080.
- **p2**: name the pf file for 9100. The existing rules are in `bootstrap/roles/macos_hermes/templates/hermes.pf.j2`; a separate anchor in `macos_node` needs its own new files. O2 and O3 run Alloy, so their touches also need `deployments/infrastructure/services.tf`, both `secrets.tf` files and the `macos_node` role. Otherwise, if they do not ship alone, they need O1.
- **p3**: add `disk[0-9]+` to the device pattern in both Disk I/O queries of `node-detail.json` and list the file under O1, or state that this panel leaves the Mac out. The operator asked for full observability, so the first fits better.

## Notes

- `nomad_alloc_targets.py` already takes its socket and output paths from the environment. An edit there re-registers Alloy on every node, so leave it out of the touches unless a change is needed.
- The Mac has no Consul agent, so the new job cannot use a Consul service block.
