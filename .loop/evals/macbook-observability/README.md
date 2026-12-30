---
type: eval
title: 'Eval: macbook-observability'
description: 'Definition of done for macbook-observability: 15 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T20:12:07+00:00'
slug: macbook-observability
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: a3dff787e392e638f5aa30770e0b4d3591faf8a5573bd5fa0ddbaa4fbffbcdb6
  at: '2026-12-30T20:12:07+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The job macbook-observability runs node exporter, the collector, Alloy and the allocation lister natively, on the MacBook only.
  Fails when: The new test fails: macbook-observability.hcl, rendered with stand-in values and parsed by `nomad job run -output`, has NodePool other than `macbook`; does not have exactly four tasks, being node exporter, the collector, Alloy and the allocation lister; has a task whose driver is not `raw_exec` or that sets `user`; or has a service whose Provider is not `nomad` (the Mac has no Consul agent).
- r2: `nomad alloc fs` cannot read a secret of the job.
  Fails when: The new test fails: in the parsed job no template reads a Vault secret, a template that does has a DestPath outside `secrets/`, or an `env` value or argument of a task holds a Vault lookup or an `Authorization` or password literal instead of the secret file's path.
- r3: The macos_node role installs the three programs from pinned builds, in the versions the cluster runs.
  Fails when: The new test fails: the macos_node role lacks a download of node exporter, Alloy or the collector contrib build for darwin amd64; one has no `sha256:` checksum of 64 hex digits; the Alloy version differs from the image tag in alloy.hcl; or the collector version is not 0.166.0.
- r4: Prometheus scrapes the Mac's node exporter and Nomad client as node hermes-macbook.
  Fails when: The new test fails: in prometheus.yml, job `node` has no target 192.168.2.32:9100 with label node=hermes-macbook, or job `nomad` has no target 192.168.2.32:4646 with that label.
- r5: Prometheus makes the Linux memory names from the Mac's own, so NodeMemoryHigh covers the Mac.
  Fails when: The new test fails: prometheus.yml's `rule_files` does not name the path prometheus.hcl renders rules.yml to; or, evaluated with tests/fixtures/promql.py on Mac samples labelled job=node, instance and node=hermes-macbook with total 100, internal 60, purgeable 10, wired 30 and compressed 17, the rules do not give node_memory_MemTotal_bytes 100 and node_memory_MemAvailable_bytes 3, each with exactly those three labels; or the NodeMemoryHigh query from cluster-health.json does not return one series for hermes-macbook on them, or returns one when internal is 50.
- r6: A full disk on the Mac gives one NodeDiskLow alert, not one per volume.
  Fails when: The new test fails: of the six mount points in the spike's output (/, /System/Volumes/Data, /System/Volumes/Preboot, /System/Volumes/VM, /System/Volumes/Update and /System/Volumes/Data/home), the mount-point filter in the job's node exporter arguments leaves any other than `/`, or leaves out `/`; or the NodeDiskLow query does not return exactly one series when every volume that is left is 5% free.
- r7: Node exporter does not publish the battery's serial number.
  Fails when: The new test fails: the node exporter task's arguments lack `--no-collector.powersupplyclass`.
- r8: The collector sends exactly the six metrics the Hosts page reads, as a darwin host named after the Nomad node.
  Fails when: The new test fails: the metrics the Mac's collector config enables, with every other metric of its scrapers set to false, are not exactly SIX_METRICS of test_otel_hostmetrics.py; its receiver sets a `root_path`; `os.type` is not `darwin`; `host.name` is not taken from Nomad's node.unique.name; or the metrics pipeline exports anywhere but http://192.168.2.29:5080/api/default.
- r9: Alloy sends the logs of the Mac's Nomad tasks to the stream `nomad` with the columns other nodes have, nomad_job included.
  Fails when: The new test fails: the Alloy config's file glob does not match /opt/nomad/data/alloc/ID/alloc/logs/hermes.stdout.0; its relabel rules, applied to that path, do not give alloc_id=ID, task=hermes and stream=stdout; `job` is not `nomad` or `host` is not Nomad's node.unique.name; the enrich step does not match on alloc_id and copy nomad_job from the file the lister writes; no nomad_acl_policy in machine_roles.tf grants read-job, and only read-job, to the lister task of job macbook-observability; or the exporter these lines reach has a `stream-name` other than `nomad`.
- r10: Alloy sends the logs of the Mac's Nomad agent and of its VM to the stream `journal`, each under its own unit.
  Fails when: The new test fails: the Alloy config does not read both /opt/nomad/log/nl.orangecluster.nomad.log and /opt/nomad/log/nl.orangecluster.sandbox.log; the two do not get different, non-empty `unit` labels; one lacks job=journald, or `host` and `nodename` from Nomad's node.unique.name; the exporter they reach has a `stream-name` other than `journal`; or the config has a `loki.source.journal` component, which macOS cannot run.
- r11: A program on the Mac can send traces over loopback, and no other machine can.
  Fails when: The new test fails: the Alloy config's OTLP receiver does not listen on exactly 127.0.0.1:4319 (gRPC) and 127.0.0.1:4320 (HTTP), or its traces do not lead to an exporter for http://192.168.2.29:5080/api/default.
- r12: Only Prometheus's node reaches node exporter on the Mac.
  Fails when: The new test fails: under the pf rules the role renders, a TCP connection to port 9100 from 192.168.2.47 is not passed, or one from 192.168.2.30, 203.0.113.9 or 2001:db8::9 is not blocked; or 192.168.2.47 is passed to port 8642 or 9119.
- r13: OpenObserve's firewall lets the Mac in on port 5080.
  Fails when: The new test fails: local.firewall_rules.openobserve in deployments/applications/services.tf has no rule `allow from 192.168.2.32 to any port 5080 proto tcp`.
- r14: The Disk I/O panel of Node Detail counts the Mac's disk0.
  Fails when: The new test fails: the device matcher in the read or the write query of the panel `Disk I/O bytes` does not fully match `disk0`, or no longer matches `sda`, `nvme0n1` and `mmcblk0`, or matches `disk0s1`.
- r15 (judgment): On the live cluster the MacBook is watched like every other node, and applying the change again changes nothing.
  Fails when: The ticket's record of the live check, in counts and with no log text, lacks one of these or shows it failing: `up` for the jobs node and nomad, every node_* metric that the Node Detail and Cluster Overview dashboards query, and every nomad_client_* metric that the Nomad dashboard queries (except nomad_client_allocs_restart and nomad_client_allocs_oom_killed, which exist only after such an event) have at least one series for hermes-macbook, in Prometheus and in OpenObserve; the six Hosts page metrics have records for hermes-macbook in OpenObserve; the stream `nomad` has a line from each of the jobs hermes and hermes-runtime and the stream `journal` one from the Mac's Nomad agent, all from the Mac; one test span sent to 127.0.0.1:4320 on the Mac is found in OpenObserve; NodeDown, NodeCPUHigh, NodeMemoryHigh and NodeDiskLow do not fire for hermes-macbook without cause; the live series that Prometheus sends to OpenObserve number under 3,000; a second run of the playbook reports changed=0 for the Mac; and a second Terraform plan of both roots shows no change except the resources that run on every apply.
