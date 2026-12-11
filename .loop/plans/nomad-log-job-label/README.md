---
type: plan
title: 'Plan: nomad-log-job-label'
description: Label every Nomad task log line in Loki and OpenObserve with the Nomad job it came from, as a new nomad_job label.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:31:43+00:00'
slug: nomad-log-job-label
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# nomad-log-job-label

<!-- This template was registered in planning. To capture an idea as a stub
instead (intent for later, promoted by the operator), write the plan with
`status: draft` in its front matter before the ticket_register tool runs.
A hand-written plan's front matter needs type: plan, title, description and
slug; the ticket_register tool fills in generated. Optional: epic, depends_on,
priority, status, strictness and blocking. -->

Relayed from: none
<!-- When this ticket carries a finding raised while building another ticket,
replace "none" with that ticket's slug and the finding, in one line (ADR 0001). -->

## Intent

Nomad task logs reach Loki and OpenObserve with `job="nomad"`, `host`,
`task`, `alloc_id` and `stream`, all taken from the log file path in
`deployments/infrastructure/services/alloy.hcl` (`local.file_match
"nomad_alloc"` and `discovery.relabel "nomad_alloc"`). The path holds no job
name. Three jobs run a task named `oauth2-proxy`
(`deployments/infrastructure/services/oauth2-proxy.hcl`,
`deployments/infrastructure/services/oauth2-proxy-registry-ui.hcl`,
`deployments/infrastructure/services/oauth2-proxy-openobserve.hcl`), so a line
with `task="oauth2-proxy"` cannot be traced to its job without looking up the
alloc id by hand.

The change adds a new label, `nomad_job`, to every Nomad task log line on
both legs (Loki and the OpenObserve `nomad` stream). The existing `job`
label stays `nomad`: 25 lines of the Grafana dashboards under
`deployments/infrastructure/services/grafana/` select `{job="nomad"}`
(for example `deployments/infrastructure/services/grafana/logs.json`), so
renaming it would blank those panels. The OpenObserve dashboards and alerts
under `deployments/applications/openobserve/` filter `job="nomad"` only on
Prometheus metrics, which this ticket does not touch.

Chosen approach:

1. Ansible sets `extra_labels = ["job_name", "task_group_name",
   "task_name", "namespace", "node_name"]` in the `nomad-driver-podman`
   plugin block of `bootstrap/roles/nomad_client/templates/nomad.hcl.j2` and
   `bootstrap/roles/nomad_server/templates/nomad.hcl.j2`. The template task
   notifies `Restart nomad`, so each node's agent restarts once. A container
   gets the labels only when it is created, so running jobs pick them up as
   they are next redeployed (R3 settles whether that needs a forced
   restart).
2. A new system job, `podman-socket-proxy`, runs
   ghcr.io/wollomatic/socket-proxy 1.14.0 pinned by digest
   (`sha256:b9e5b7e320287ea329229c9cbe9c2f78492befe408c4510c6c76cd897696fa88`,
   the multi-arch index, released 2026-11-21, with an arm64 image) on every
   node. It mounts the root podman socket and runs as `user = "root"`: the
   image's default uid 65534 cannot open the root-only socket and exits
   (spike:nomad-log-job-label/3). It runs with `network_mode = "host"`, like Alloy, and listens on the
   node's 127.0.0.1:2375 only (its
   default `-allowfrom` is 127.0.0.1/32; the port is free on all five nodes,
   spike:nomad-log-job-label/5), and passes only `GET` on
   `^/(v1\.[0-9]+/)?(_ping|version|containers/json|networks)$`. Alloy's
   `discovery.docker` calls all four with a version prefix on every refresh.
   Without `networks` it finds 0 targets and still reports healthy, so a wrong
   allowlist fails silently. Every other method and path, including
   container inspect, logs, archive and exec, gets refused. The
   operator chose this on 2026-12-11 over mounting the socket into Alloy,
   which would give Alloy root-level control of each node.
3. Alloy's file targets stay exactly as they are today: the same glob, the
   same label set. `discovery.docker` reads the containers through the proxy,
   and a `discovery.relabel` keeps only `alloc_id` and `nomad_job` (from the
   container's `com.hashicorp.nomad.job_name` label, read as `__meta_docker_container_label_com_hashicorp_nomad_job_name`, with `alloc_id` from `..._com_hashicorp_nomad_alloc_id`; spike:nomad-log-job-label/6). A `loki.enrich` component between
   `loki.source.file "nomad_alloc"` and its two receivers matches each line's
   `alloc_id` against those targets and copies `nomad_job` onto the line.
   `loki.enrich` returns every entry, matched or not (`Run` in
   internal/component/loki/enrich/enrich.go in the Alloy repo at v1.19.2), so a line whose
   container is briefly gone, or whose task is not podman, still ships,
   only without `nomad_job`. `loki.enrich` is marked experimental in v1.19.2,
   so Alloy runs with `--stability.level=experimental`.

Why the labels are added after the source, not on the file targets:
spike:nomad-log-job-label/1 showed that Alloy v1.19.2 keys read positions by
path plus the target's label string. Adding a label to the targets replays
every file from the top. A target that drops out of discovery also loses its
saved position and replays from the top when it comes back, so file targets
built from `discovery.docker` would replay a task's whole log on every
in-place restart. Keeping the targets unchanged means the rollout replays
nothing: positions on the `alloy_data` volume keep matching. No
`stage.drop` guard is needed. R4 checks that claim before the build.

Coverage: every task in the repo runs on the podman driver (43 of 43
`driver =` lines under `deployments/`). `raw_exec` is enabled on servers and
clients but no tracked job uses it. A future non-podman task keeps shipping
its logs, just without `nomad_job`. The same goes for lines written by an
alloc whose container has already been removed.

Loki cardinality: `nomad_job` adds no streams in steady state, because
`alloc_id` is already a label and each alloc belongs to exactly one job. An
alloc whose lines arrive both with and without `nomad_job` (container not
yet discovered, or already gone) makes two streams for that alloc. This
lasts at most one `discovery.docker` refresh (5 s default). OpenObserve turns
labels into columns, which the comment above `otelcol.receiver.loki "nomad"`
notes cost no memory.

Outcome that shows it worked: in OpenObserve, the `nomad` stream returns
lines from all three `oauth2-proxy` tasks, each with a different
`nomad_job` (`oauth2-proxy`, `oauth2-proxy-registry-ui`,
`oauth2-proxy-openobserve`), and `{job="nomad", nomad_job="oauth2-proxy"}`
in Loki returns only the dash gate's lines. Applying the change re-sends no
earlier lines.

Gradual coverage means the apply recreates none of the three `oauth2-proxy`
containers, so they would not carry the labels yet. To check the outcome, the
builder restarts the one alloc of each of those three jobs (`nomad alloc
restart`), which recreates its container. The three are stateless gates that
read only static KV secrets (the OIDC client and the cookie secret, so
sessions survive), and a restart costs a few seconds of
gate downtime and nothing else. No other job is restarted for the check.

Live spikes for R1 and R3 are approved (operator, 2026-12-11) on one arm64
worker, not firebat. The spike changes that node's driver config, restarts
its Nomad agent, redeploys one small job, then puts the config back.

Rejected:

- File targets built from `discovery.docker`, or joined to it with
  `array.combine_maps`: either one puts a discovery-driven label or
  membership on the file target. Per spike:nomad-log-job-label/1, that
  replays the file on every rollout and every time a container leaves and
  returns.
- Mounting the root podman socket straight into Alloy: the operator rejected
  it on 2026-12-11 because it gives Alloy full control of every container.
- Alloy `discovery.nomad`: it lists only Nomad-provider services, and most
  jobs here register in Consul, while tasks with no service would get no
  label at all.
- Alloy `remote.http` against the Nomad allocations API: Alloy would need a
  brokered Nomad token (a new Vault role in
  `deployments/infrastructure/machine_roles.tf`), and its allocation JSON
  holds nested values that cannot be discovery targets.
- `discovery.consul` as the `loki.enrich` source: the Consul service id
  carries the alloc id but not the job name, and only tasks with a service
  appear.
- Renaming `job` to the Nomad job name: breaks every Grafana log panel and
  changes Loki stream identity for all Nomad logs.
- OpenObserve enrichment tables: a table mapping alloc id to job would be
  stale after every deploy, and Loki would still lack the label.

## Problems

- P1: Nomad task log lines carry no Nomad job name, because Alloy builds their labels only from the log file path, which holds the alloc id and task but not the job
- P2: The `nomad-driver-podman` plugin config on clients and servers sets no `extra_labels`, so podman containers carry no Nomad job name that Alloy could read
- P3: The only way for Alloy to list containers today is the root podman socket, which grants full control of every container on the node
- P4: `docs/reference/monitoring.md` and `.okf/components/observability-pipeline.md` list the Nomad log labels without a job label

## Goals

- G1: An operator can tell which Nomad job a log line came from in OpenObserve and in Loki, without breaking queries that select `job="nomad"` and without re-sending earlier lines
- G2: Alloy reads container labels with no power to change or inspect containers
- G3: The docs and the knowledge bundle name the new label and the socket proxy

## Outcomes

### O1: Podman containers carry Nomad job, group, task, namespace and node labels
- kind: support
- goal: G1
- fixes: P2
- needs: none
- touches: `bootstrap/roles/nomad_client/templates/nomad.hcl.j2`, `bootstrap/roles/nomad_server/templates/nomad.hcl.j2`
- checked by: `podman inspect` on a container recreated after the Ansible run shows the `com.hashicorp.nomad.job_name` label, on one client and on the server
- seen by: nobody

### O2: A podman-socket-proxy system job serves GET-only container listing on 127.0.0.1:2375
- kind: support
- goal: G2
- fixes: P3
- needs: none
- touches: `new:deployments/infrastructure/services/podman-socket-proxy.hcl`, `deployments/infrastructure/services.tf`, `new:cli/tests/test_podman_socket_proxy.py`, `.okf/architecture/cluster-c4/observability.drawio`, `.okf/architecture/cluster-c4/observability.drawio.png`
- checked by: `new:cli/tests/test_podman_socket_proxy.py` (image pinned by digest, `user = "root"`, loopback listener, only `-allowGET` set, with the path allowlist including `networks` and the `/v1.NN/` prefix) and `cli/tests/test_cluster_c4.py`; on a node, a `POST` and a container-inspect `GET` through the proxy are refused while `containers/json` answers
- seen by: calling code

### O3: Alloy adds nomad_job to every Nomad task log line on both legs, after the file source
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1, O2
- touches: `deployments/infrastructure/services/alloy.hcl`, `cli/tests/test_alloy.py`
- checked by: tests in `cli/tests/test_alloy.py` that the `nomad_alloc` file targets and their labels are unchanged, that `loki.source.file "nomad_alloc"` forwards only to `loki.enrich`, which feeds `loki.write.default` and `loki.process.nomad_trace_id`, and that `discovery.docker` dials 127.0.0.1:2375; then, after restarting the one alloc of each of the three `oauth2-proxy` jobs so their containers are recreated with the labels, an OpenObserve query showing three distinct `nomad_job` values for `task="oauth2-proxy"`, and no rise in Loki line counts per host at the apply
- seen by: operator

### O4: The monitoring reference and the observability pipeline page name nomad_job and the socket proxy
- kind: support
- goal: G3
- fixes: P4
- needs: O3
- touches: `docs/reference/monitoring.md`, `.okf/components/observability-pipeline.md`
- checked by: `kmctl check`
- seen by: operator

## Could invalidate this plan

- R1: nomad-driver-podman 0.6.4 may not write `extra_labels` onto the
  container, or Alloy v1.19.2's `discovery.docker` may not read them over
  podman 3.4.4's Docker-compatible API. Either way the job name has no
  source and the approach fails. Does not hold (spike:nomad-log-job-label/6,
  live on radxa, podman 4.9.3): a container recreated with `extra_labels`
  set carried `com.hashicorp.nomad.{alloc_id,job_name,task_group_name,
  task_name,namespace,node_name}`, and Alloy v1.19.2 `discovery.docker`
  listed it with `__meta_docker_container_label_com_hashicorp_nomad_job_name`
  within 11 s. Podman 3.4.4 on the jammy nodes is not tested live. The
  builder confirms it on orangepi or localstack at rollout.
- R2: Labels that change on a file target, or a target that drops out of
  discovery, replay that file from the top. Settled by
  spike:nomad-log-job-label/1: the plan keeps the file targets and their
  labels unchanged and adds `nomad_job` after the source.
  spike:nomad-log-job-label/2 confirms the new design: inserting
  `loki.enrich` after `loki.source.file` kept both positions keys and
  offsets and re-sent 0 of 6 earlier lines.
- R3: A Nomad agent restart may not keep running tasks, or running
  containers may never gain the new labels without their allocations being
  recreated, which turns the rollout into a restart of every job on the
  cluster. Half holds (spike:nomad-log-job-label/4, live on radxa): the
  agent restart kept 17 of 18 containers. The one that restarted was dash
  `backend`, whose `nomad/creds/dash_read` template uses
  `change_mode = restart` and restarts on every agent restart anyway. Running
  containers do not gain labels: only recreated ones carry them. The
  operator chose gradual coverage on 2026-12-11. Each job gets `nomad_job`
  at its next deploy or restart, and lines without it ship unlabelled. No
  forced restarts, so embark's Redis keeps its Vault-minted users. spike:nomad-log-job-label/7 checks this changed claim against the recorded runs: no task lost on agent restart, recreated containers labelled, Redis untouched, unlabelled lines ship undelayed.
- R4: `loki.enrich` in Alloy v1.19.2, under `--stability.level=experimental`,
  may not behave as the source reads. It might drop or delay unmatched lines,
  fail to carry `nomad_job` through `otelcol.receiver.loki` into an
  OpenObserve column, or change read positions after all, so the rollout
  would replay files. Does not hold (spike:nomad-log-job-label/2): on
  the Alloy v1.19.2 image with the real glob and relabel rules, unmatched
  lines passed with no `nomad_job` and no delay, matched lines carried
  `nomad_job` as an OTLP attribute, and a restart with the enrich step
  re-sent nothing.
- R5: ghcr.io/wollomatic/socket-proxy 1.14.0 may not work in front of
  root podman 3.4.4 under nomad-driver-podman. The image may run as a
  non-root user that cannot open the root-owned socket, 127.0.0.1:2375 may
  be taken on a node, or `discovery.docker` may need a path (such as
  `networks`) that a GET-only allowlist without container inspect cannot
  serve. Settled with two design changes (spike:nomad-log-job-label/3,
  local podman 3.4.4 arm64): the proxy must run as root, and the allowlist
  must include `networks` with a `/v1.NN/` prefix. With those, Alloy listed
  the labelled container and every forbidden call was refused (405 or 403).
  spike:nomad-log-job-label/5: 2375 is free on all five nodes, and the
  socket is root-only. firebat, raspberry and radxa run podman 4.9.3, not
  3.4.4, so the builder checks the proxy and `discovery.docker` on a 4.9.3
  node before rolling out.
