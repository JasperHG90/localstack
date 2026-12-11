---
type: eval
title: 'Eval: nomad-log-job-label'
description: 'Definition of done for nomad-log-job-label: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:03:17+00:00'
slug: nomad-log-job-label
signoff:
  signer: delegated:jasperginn@gmail.com/nomad-log-job-label-driver
  hash: b278ff00a0dd2eb9405a0d31faf7152e25d0b4612a6ccd3107192b80c951aac6
  at: '2026-12-11T09:03:17+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: the nomad-driver-podman plugin block in both bootstrap/roles/nomad_client/templates/nomad.hcl.j2 and bootstrap/roles/nomad_server/templates/nomad.hcl.j2 sets extra_labels to job_name, task_group_name, task_name, namespace and node_name
  Fails when: either template lacks that extra_labels line inside its nomad-driver-podman plugin block, or lists other labels
- r2: O2: deployments/infrastructure/services/podman-socket-proxy.hcl is a system job on the podman driver that runs ghcr.io/wollomatic/socket-proxy pinned by the 1.14.0 digest, as user root, with host networking, mounting the root podman socket, listening on 127.0.0.1:2375, with -allowGET set to exactly ^/(v1\.[0-9]+/)?(_ping|version|containers/json|networks)$ and no other -allow method flag; services.tf deploys it as nomad_job "podman_socket_proxy"
  Fails when: the image is not pinned by that digest, user is not root, network_mode is not host, the listener is not loopback port 2375, the allowlist differs, any other -allow<METHOD> flag appears, or services.tf has no nomad_job podman_socket_proxy loading that file
- r3: O2: the observability C4 diagram draws a podman_socket_proxy box, so every deployed Nomad job still has one
  Fails when: cli/tests/test_cluster_c4.py fails
- r4: O3: in alloy.hcl the nomad_alloc file targets and their relabel rules are unchanged; loki.source.file "nomad_alloc" forwards only to loki.enrich; loki.enrich matches on alloc_id, copies only nomad_job and forwards to loki.write.default and loki.process.nomad_trace_id; discovery.docker dials tcp://127.0.0.1:2375; a discovery.relabel keeps only alloc_id and nomad_job from the com_hashicorp_nomad_alloc_id and com_hashicorp_nomad_job_name container labels; Alloy runs with --stability.level=experimental
  Fails when: any of those wiring facts differs, or the file target glob or its job/host/alloc_id/task/stream labels change
- r5: O4: docs/reference/monitoring.md and .okf/components/observability-pipeline.md name the nomad_job label and the podman-socket-proxy job, and every gate passes
  Fails when: either page omits nomad_job or podman-socket-proxy, or just pre_commit, the cli tests or kmctl check fails
- r6 (judgment): Live, after the Ansible rollout and the infrastructure apply: a recreated container on a client and on the server carries com.hashicorp.nomad.job_name; through the proxy on a podman 4.9.3 node and a 3.4.4 node, containers/json answers while a POST and a container-inspect GET are refused; after restarting the one alloc of each of the three oauth2-proxy jobs, the OpenObserve nomad stream shows task=oauth2-proxy lines with three distinct nomad_job values (oauth2-proxy, oauth2-proxy-registry-ui, oauth2-proxy-openobserve); Loki {job="nomad", nomad_job="oauth2-proxy"} returns only the dash gate's lines; Loki line counts per host show no replay spike at the apply
  Fails when: a recreated container lacks the label, the proxy answers a POST or an inspect, fewer than three distinct nomad_job values appear for task=oauth2-proxy, the Loki query returns another job's lines, or per-host line counts jump at the apply
