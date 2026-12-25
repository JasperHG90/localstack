---
type: eval
title: 'Eval: openobserve-infra-views'
description: 'Definition of done for openobserve-infra-views: 10 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:41:57+00:00'
slug: openobserve-infra-views
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: a77f26aaa4231617dfb9dd4cedce0d4d286126b679705593ea02feff8d71df97
  at: '2026-12-09T20:41:57+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: deployments/infrastructure/secrets.tf writes a non-empty placeholder at default/otel-hostmetrics/openobserve with lifecycle ignore_changes and disable_read, and deployments/applications/secrets.tf holds a second terraform_data that runs scripts/openobserve_mint_ingest_token.sh with that KV path and token name alloy, copying the existing alloy token instead of minting one, depends_on terraform_data.openobserve_alloy_token, and passes the token and root password only on stdin or in the environment, never on argv
  Fails when: the placeholder is missing, empty, or lacks ignore_changes or disable_read; the second terraform_data is missing, runs another script, writes another path, uses a token name other than alloy, or does not depend on terraform_data.openobserve_alloy_token; or the token or root password appears in any command line
- r2: O2: deployments/infrastructure/services/otel-hostmetrics.hcl, registered as nomad_job.otel_hostmetrics in deployments/infrastructure/services.tf, is a system job whose image is the opentelemetry-collector-contrib index pinned by digest alone (sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f, no tag), runs as the image's default user, uses host networking, binds / read-only at /hostfs, sets memory = 128 with no memory_max and env GOMEMLIMIT=100MiB
  Fails when: the job is not type system, the image carries a tag or another digest, the task sets a user, the network mode is not host, / is not mounted read-only at /hostfs, memory is not 128, memory_max is set, or GOMEMLIMIT is not 100MiB
- r3: O2: the collector config has one receiver, host_metrics with root_path /hostfs, whose cpu, load, memory, filesystem and network scrapers enable exactly system_cpu_time, system_cpu_load_average_15m, system_memory_usage, system_memory_utilization, system_filesystem_usage and system_network_io; the filesystem scraper sets include_virtual_filesystems: true and excludes mount points ^/run/.+ and ^/var/lib/(docker|containers)/.+ and the pseudo filesystem types the plan lists; the disk scraper is off
  Fails when: another receiver exists, root_path is not /hostfs, the enabled metric set differs from those six, include_virtual_filesystems is not true, a listed mount-point or filesystem-type exclusion is missing, or the disk scraper is on
- r4: O2: the metrics pipeline is [memory_limiter, resource/host, batch] with memory_limiter first at check_interval 1s, limit_mib 100, spike_limit_mib 20; resource/host sets host.name from the Nomad node name (node.unique.name) and os.type to linux; the one exporter is otlp_http to http://192.168.2.29:5080/api/default with basic_auth reading the token rendered from secrets/ with change_mode restart; components use the names host_metrics, otlp_http and basic_auth, not the deprecated aliases
  Fails when: memory_limiter is not first or its settings differ, host.name does not come from node.unique.name, os.type is not linux, the exporter endpoint or auth differ, the token is not read from secrets/, there is a second exporter, or a deprecated alias (hostmetrics, otlphttp, basicauth) is used
- r5: the repo-wide jobspec image test still passes with the new job, so its image reference meets the same rules as every other jobspec
  Fails when: tests/test_jobspec_images.py fails
- r6: a draft decision record written with kmctl new records the OpenTelemetry Collector contrib job with only the hostmetrics receiver for host metrics, rejecting Alloy's node_* route and the experimental alloy otel engine
  Fails when: no record in .okf/decisions with status draft mentions hostmetrics
- r7: repo hooks, the CLI suite and the knowledge bundle pass, with observability-pipeline.md and openobserve.md naming the job, its token path and its memory
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r8 (judgment): right before the infrastructure apply, the builder reruns spike 10's Prometheus query on nomad_client_unallocated_memory and records all five nodes' unallocated memory in .okf/components/observability-pipeline.md, and applies only if every node has at least 128 MB
  Fails when: the query was not rerun, any of the five numbers is missing from the record, or the apply went ahead with a node under 128 MB
- r9 (judgment): after both applies, OpenObserve's Infra > Hosts lists five hosts by Nomad node name with os_type linux and CPU, memory, disk and load filled; each host's memory percentage is within 3 points of the node's own used percentage and its / size matches df on that node; OpenObserve holds exactly six system_* metrics streams; the otel-hostmetrics KV value equals default/alloy/openobserve and OpenObserve still lists one alloy token
  Fails when: a node is missing from Hosts or lacks os_type linux, a host's memory percentage is more than 3 points off the node's used percentage, its / size differs from df, the system_* stream count is not six, the KV values differ, or a second alloy token exists
- r10 (judgment): a day after the apply, no allocation of the otel-hostmetrics job shows an OOM kill or a restart
  Fails when: any allocation of the job shows an OOM kill or a restart count above zero
