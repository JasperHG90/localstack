---
type: eval
title: 'Eval: nomad-log-job-label'
description: 'Definition of done for nomad-log-job-label: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:52:42+00:00'
slug: nomad-log-job-label
signoff:
  signer: delegated:jasperginn@gmail.com/nomad-log-job-label-driver
  hash: e3c77d038293500024d30c7440e369bd054bd0de461a6d8546e3e9c60f768481
  at: '2026-12-11T10:52:42+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: deployments/infrastructure/machine_roles.tf holds nomad_acl_policy "alloy_nomad_allocs" on provider nomad.manage, attached by job_acl to namespace default, job alloy, group alloy, task nomad-allocs, granting only read-job in namespace default
  Fails when: the policy is missing, uses another provider, its job_acl names another namespace, job, group or task, or its rules grant anything beyond read-job in namespace default
- r2: O2: nomad_alloc_targets.py, run against a real HTTP server on a Unix socket, sends GET /v1/allocations with the node filter, task_states=false and the X-Nomad-Token header, writes one file-SD target per alloc labelled alloc_id and nomad_job, replaces the file by rename, keeps the last good file when the API answers an error, and holds no ${ or %{
  Fails when: the request lacks the token, the node filter or task_states=false, a target or label is wrong, the file is written in place, an API error clears or corrupts the file, or the script holds ${ or %{
- r3: O2: the alloy job has a nomad-allocs task, a poststart sidecar on podman with restart mode delay, running python pinned by the 3.13-alpine digest, with identity env = true, NODE_ID from ${node.unique.id}, and a template with <<<< delimiters whose plain heredoc data, after the script services.tf passes from file() is filled in, is that script byte for byte plus the heredoc's closing newline; the sidecar reserves 20 MB and 20 MHz, Alloy 108 MB and 180 MHz with GOMEMLIMIT=92MiB, and neither has memory_max
  Fails when: any of those facts differs, the hook is prestart, the restart mode is not delay, the script variable is indented, or the job's totals are not 128 MB and 200 MHz
- r4: O3: in alloy.hcl the nomad_alloc file targets and their relabel rules are unchanged; loki.source.file "nomad_alloc" forwards only to loki.enrich; loki.enrich matches on alloc_id, copies only nomad_job from discovery.file reading /alloc/nomad_allocs.json, and forwards to loki.write.default and loki.process.nomad_trace_id; Alloy runs with --stability.level=experimental; every earlier Alloy test still passes
  Fails when: any of those wiring facts differs, the file target glob or its job/host/alloc_id/task/stream labels change, or another test in test_alloy.py fails
- r5: O4 and O5: docs/reference/monitoring.md and .okf/components/observability-pipeline.md name nomad_job and the nomad-allocs poller; both Ansible Nomad templates set extra_labels in the nomad-driver-podman block; every gate passes
  Fails when: either page omits nomad_job or nomad-allocs, a template lacks extra_labels, or just pre_commit, the cli tests or kmctl check fails
- r6 (judgment): Live, around the infrastructure apply: before it, podman pull of the pinned python digest succeeds on all five nodes as the user the podman driver runs as; after it, all five alloy allocs run both tasks and each node's nomad_allocs.json lists its allocs with job names; the OpenObserve nomad stream shows task=oauth2-proxy lines with three distinct nomad_job values (oauth2-proxy, oauth2-proxy-registry-ui, oauth2-proxy-openobserve); Loki {job="nomad", nomad_job="oauth2-proxy"} returns only the dash gate's lines; Loki line counts per host show no replay spike at the apply; the apply plan changed nothing but the alloy job and the new policy, and kept the databases-metrics transform statements
  Fails when: a pull fails on a node, an alloy alloc is not running both tasks on a node, a node's file is missing or empty, fewer than three distinct nomad_job values appear for task=oauth2-proxy, the Loki query returns another job's lines, per-host line counts jump at the apply, or the plan touched anything else
