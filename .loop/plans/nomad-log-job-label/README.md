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
renaming it would blank those panels.

Replanned on 2026-12-11. The first design read container labels through a
podman socket proxy, but podman 3.4.4 (jetson-orin-nano, orangepi4a) reports
no network for a host-network container, so Alloy's `discovery.docker` made
no target for any task there (spike:nomad-log-job-label/8). The operator
chose a source that does not touch the container runtime. Chosen approach:

1. The Alloy system job gains a second task, `nomad-allocs`, a poststart
   sidecar on the podman driver, so Alloy does not wait for it to start. It
   has its own `restart { mode = "delay" }`, so a poller that keeps crashing
   waits and tries again instead of failing the allocation, which would stop
   Alloy on that node. A failed image pull does fail the allocation whatever
   the restart policy says, so the apply pulls the pinned image on all five
   nodes first. It runs
   `deployments/infrastructure/services/alloy/nomad_alloc_targets.py` on
   docker.io/library/python 3.13-alpine pinned by digest
   (`sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5`).
   With `identity { env = true }` it gets its workload identity token, and
   every 10 s it asks the Nomad Task API socket
   (api.sock in its secrets dir) for `GET /v1/allocations` filtered to
   its own node (`NODE_ID` from `${node.unique.id}`). It writes one
   Prometheus file-SD target per alloc, labels `alloc_id` and `nomad_job`
   (the alloc's JobID), to nomad_allocs.json in the shared alloc
   dir, by writing a temporary file and renaming it. On an error it keeps the
   last good file and tries again. The script is a native file loaded with
   `file()` in `deployments/infrastructure/services.tf` and rendered by a
   template with `<<<<`/`>>>>` delimiters. As with
   `deployments/applications/services/hermes/ov_auth_proxy.py`, the variable
   sits alone at column 0 of a plain `<<` heredoc: indented, only the first
   line of the file would carry the indent, and Python would refuse it. The
   script must hold no `${` or `%{`, which the jobspec parser would read.
2. A Nomad ACL policy, `nomad_acl_policy "alloy_nomad_allocs"` in
   `deployments/infrastructure/machine_roles.tf` beside the other Nomad
   policies, is attached by `job_acl` to job `alloy`, group `alloy`, task
   `nomad-allocs`, and grants only `namespace "default" { capabilities =
   ["read-job"] }`. No token is brokered. spike:nomad-log-job-label/9 showed
   this lists the node's allocs on podman 3.4.4 (jetson, 61 allocs) and 4.9.3
   (radxa, 16 allocs, both oauth2-proxy jobs among them), at about 16 MB peak
   RSS.
3. Alloy's file targets stay exactly as they are today: the same glob, the
   same label set. `discovery.file "nomad_allocs"` reads that file
   from the alloc dir (`refresh_interval = "15s"`; a rename is seen
   within about 5 s). A `loki.enrich` component between
   `loki.source.file "nomad_alloc"` and its two receivers matches each line's
   `alloc_id` against those targets and copies `nomad_job` onto the line.
   `loki.enrich` returns every entry, matched or not (`Run` in
   internal/component/loki/enrich/enrich.go in the Alloy repo at v1.19.2), so
   a line of an alloc not yet in the file still ships, only without
   `nomad_job`. `loki.enrich` is experimental in v1.19.2, so Alloy runs with
   `--stability.level=experimental`. spike:nomad-log-job-label/11 showed
   matched lines carry `nomad_job` on the Loki leg and as an OTLP attribute,
   and unmatched lines pass.

Resources: oversubscription is off, so a task's `memory` is its hard limit,
and orangepi4a and ubuntu have no memory left to reserve
(spike:nomad-log-job-label/12). A system job that asks for more fails to
place there and stops shipping that node's logs. So the poller's share comes
out of Alloy's, for memory and CPU alike, and the job's totals stay 128 MB
and 200 MHz: the poller gets 20 MB and 20 MHz, Alloy 108 MB and 180 MHz.
spike:nomad-log-job-label/14 measured what that rests on:

- Under a hard 16 MB limit with no swap, the poller handled a 300-alloc
  response (5x jetson's 60) at a 14.0 MiB cgroup peak, 9 MB of it
  anonymous. 20 MB leaves about 6 MB above that.
- Alloy was not OOM-killed in the last 7 days on any node. Its Go heap in use
  is 35 to 63 MiB, and its next GC target at most 85 MiB. Its cgroup touches
  128 MB on two nodes only with page cache the kernel reclaims.
- Alloy gets `GOMEMLIMIT=92MiB`, so its garbage collector holds the Go
  runtime under the 108 MB limit, with room left for the binary's pages.

The poller asks for `task_states=false`, which cuts jetson's response from
183 KB to 53 KB. The unused `memory_max = 256` on Alloy is dropped, because
oversubscription is off and Nomad warns that it is ignored.

Why the labels are added after the source, not on the file targets:
spike:nomad-log-job-label/1 showed that Alloy v1.19.2 keys read positions by
path plus the target's label string. Adding a label to the targets replays
every file from the top. Keeping the targets unchanged means the rollout
replays nothing: spike:nomad-log-job-label/2 showed inserting `loki.enrich`
after `loki.source.file` kept both positions keys and offsets and re-sent 0
of 6 earlier lines.

Coverage: every alloc on the node is in the file within one poll (10 s) plus
the rename pickup, whatever its driver or network mode, and whenever its
container was created, so no job needs a restart for coverage. Two gaps: a
line of a brand-new alloc written before the next poll, and the backlog Alloy
reads in its first moments after a restart, before discovery.file publishes
its first targets (spike:nomad-log-job-label/11). Both ship without
`nomad_job`.

Loki cardinality: `nomad_job` adds no streams in steady state, because
`alloc_id` is already a label and each alloc belongs to exactly one job. An
alloc whose lines arrive both with and without `nomad_job` makes two streams
for that alloc for at most one poll. OpenObserve turns labels into columns,
which the comment above `otelcol.receiver.loki "nomad"` notes cost no memory.

The `nomad-driver-podman` `extra_labels` setting from the first design is
already live on all five nodes (rolled out 2026-12-11, one node at a time).
This plan no longer reads it. It stays, and goes into the Ansible templates so
the repo matches the nodes: reverting it would restart every Nomad agent
again, which restarts embark and the dash backend through their own
`change_mode = restart` templates (spike:nomad-log-job-label/4), and the
labels let `podman ps --filter label=com.hashicorp.nomad.job_name=JOB` find a
job's containers. The live file carries a comment that names Alloy. The
committed comment does not, so the next Ansible run rewrites the file once.

Rebased on main at the databases-metrics change to `alloy.hcl`, which another
ticket applied on 2026-12-11: this ticket's apply must carry that change, not
revert it.

Outcome that shows it worked: in OpenObserve, the `nomad` stream returns
lines from all three `oauth2-proxy` tasks, each with a different
`nomad_job` (`oauth2-proxy`, `oauth2-proxy-registry-ui`,
`oauth2-proxy-openobserve`), and `{job="nomad", nomad_job="oauth2-proxy"}`
in Loki returns only the dash gate's lines. Applying the change re-sends no
earlier lines. No restart of the oauth2-proxy jobs is needed, because the
source does not depend on when a container was created.

Rejected:

- Container labels through `discovery.docker` and a GET-only socket proxy:
  podman 3.4.4 reports no network for host-network containers, so two nodes
  get no targets (spike:nomad-log-job-label/8).
- File targets built from a discovery-driven label, or joined to one with
  `array.combine_maps`: per spike:nomad-log-job-label/1, that replays the file
  on every rollout and every time an alloc leaves and returns.
- A brokered Nomad token for Alloy through Vault (a new role in
  `deployments/infrastructure/machine_roles.tf`): workload identity needs no
  broker, no renewal and no secret in Vault.
- Alloy `remote.http` against the Nomad API: Alloy cannot turn the
  allocations JSON into targets, because its config language has no map over
  an array.
- Alloy `discovery.nomad` or `discovery.consul`: they list services, not
  allocs, and tasks with no service would get no label.
- Reading the job name from the alloc dir: it holds only task dirs and the
  API socket.
- A separate system job for the poller: it needs its own memory on nodes with
  none left, and a host volume to share the file with Alloy.
- Renaming `job` to the Nomad job name: breaks every Grafana log panel and
  changes Loki stream identity for all Nomad logs.

## Problems

- P1: Nomad task log lines carry no Nomad job name, because Alloy builds their labels only from the log file path, which holds the alloc id and task but not the job
- P2: Alloy has no list of the node's allocations with their job names, and container labels cannot supply one on podman 3.4.4
- P3: No Nomad ACL policy lets a workload list allocations
- P4: `docs/reference/monitoring.md` and `.okf/components/observability-pipeline.md` list the Nomad log labels without a job label
- P5: The Ansible Nomad templates lack the `extra_labels` setting already live on all five nodes

## Goals

- G1: An operator can tell which Nomad job a log line came from in OpenObserve and in Loki, without breaking queries that select `job="nomad"` and without re-sending earlier lines
- G2: The job list comes from Nomad itself with the least grant that works, on every node whatever its podman version
- G3: The docs and the knowledge bundle name the new label and where it comes from
- G4: The repository matches what runs on the nodes

## Outcomes

### O1: The alloy job's nomad-allocs task may read jobs in the default namespace and nothing else
- kind: support
- goal: G2
- fixes: P3
- needs: none
- touches: `deployments/infrastructure/machine_roles.tf`, `cli/tests/test_alloy.py`
- checked by: tests in `cli/tests/test_alloy.py` that `nomad_acl_policy "alloy_nomad_allocs"` uses `provider = nomad.manage`, attaches by `job_acl` to namespace default, job `alloy`, group `alloy`, task `nomad-allocs`, and grants only `read-job` in namespace default
- seen by: nobody

### O2: A nomad-allocs sidecar writes the node's allocs as file-SD targets into the alloc dir
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `new:deployments/infrastructure/services/alloy/nomad_alloc_targets.py`, `deployments/infrastructure/services/alloy.hcl`, `deployments/infrastructure/services.tf`, `new:cli/tests/test_nomad_alloc_targets.py`, `cli/tests/test_alloy.py`
- checked by: `new:cli/tests/test_nomad_alloc_targets.py` (against a real HTTP server on a Unix socket in a temp dir: the request carries the token, the node filter and `task_states=false`, the file holds one target per alloc with `alloc_id` and `nomad_job`, it is replaced by rename, an API error keeps the last good file; the script holds no `${` or `%{`) and tests in `cli/tests/test_alloy.py` (poststart sidecar on podman with `restart { mode = "delay" }`, image pinned by digest, `identity { env = true }`, `NODE_ID` from `${node.unique.id}`, template with `<<<<` delimiters whose data, after Terraform fills the variable, is the script file byte for byte, memory 20 and CPU 20 for the sidecar, memory 108 and CPU 180 for Alloy with `GOMEMLIMIT=92MiB`, totals 128 and 200)
- seen by: calling code

### O3: Alloy adds nomad_job to every Nomad task log line on both legs, after the file source
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `deployments/infrastructure/services/alloy.hcl`, `cli/tests/test_alloy.py`
- checked by: tests in `cli/tests/test_alloy.py` that the `nomad_alloc` file targets and their labels are unchanged, that `loki.source.file "nomad_alloc"` forwards only to `loki.enrich`, which feeds `loki.write.default` and `loki.process.nomad_trace_id`, matches on `alloc_id` and copies only `nomad_job` from `discovery.file` reading nomad_allocs.json in the alloc dir, and that Alloy runs with `--stability.level=experimental`; then, after the apply, an OpenObserve query showing three distinct `nomad_job` values for `task="oauth2-proxy"`, a Loki query for `nomad_job="oauth2-proxy"` returning only the dash gate's lines, and no rise in Loki line counts per host at the apply; before the apply, `podman pull` of the pinned python digest succeeds on all five nodes, and after it all five alloy allocs run both tasks
- seen by: operator

### O4: The monitoring reference and the observability pipeline page name nomad_job and the poller
- kind: support
- goal: G3
- fixes: P4
- needs: O3
- touches: `docs/reference/monitoring.md`, `.okf/components/observability-pipeline.md`
- checked by: `kmctl check`
- seen by: operator

### O5: The Ansible Nomad templates carry the live extra_labels setting
- kind: behaviour
- goal: G4
- fixes: P5
- needs: none
- touches: `bootstrap/roles/nomad_client/templates/nomad.hcl.j2`, `bootstrap/roles/nomad_server/templates/nomad.hcl.j2`
- checked by: `ansible-playbook --check --diff` against one worker shows only a comment line differing in the node's Nomad config, and `podman ps --filter label=com.hashicorp.nomad.job_name=embark` on jetson-orin-nano lists embark's container
- seen by: operator

## Could invalidate this plan

- R1: The workload identity, with a `job_acl` policy granting only
  `read-job`, may not list allocations over the Task API socket under
  nomad-driver-podman, or not on podman 3.4.4. Does not hold
  (spike:nomad-log-job-label/9): on jetson (3.4.4) and radxa (4.9.3) the
  poller listed 61 and 16 allocs, each with its job id.
- R2: Labels that change on a file target, or a target that drops out of
  discovery, replay that file from the top. Settled by
  spike:nomad-log-job-label/1: the plan keeps the file targets and their
  labels unchanged and adds `nomad_job` after the source.
  spike:nomad-log-job-label/2 confirms that inserting `loki.enrich` after
  `loki.source.file` keeps positions and re-sends nothing.
- R3: `discovery.file` feeding `loki.enrich` may not label lines, may drop or
  delay unmatched ones, or may not see a file replaced by rename. Does not
  hold (spike:nomad-log-job-label/11): matched lines carried `nomad_job` on
  both legs, unmatched lines passed, and a renamed file was seen within
  4.4 s. Lines read before the first file load ship unlabelled, which the
  plan accepts.
- R4: The poller may not fit: no node may have memory for it, taking it
  from Alloy may starve Alloy, or the poller may outgrow its own limit. Settled
  by spike:nomad-log-job-label/12 (orangepi4a and ubuntu have no memory left,
  oversubscription is off) and spike:nomad-log-job-label/14 (the poller peaks
  at 14.0 MiB for 5x jetson's allocs under a hard 16 MB with no swap; Alloy
  had no OOM kill in 7 days and its Go heap stays under 64 MiB, with next GC
  at most 85 MiB). Hence 20 MB for the poller, 108 MB and
  `GOMEMLIMIT=92MiB` for Alloy. spike:nomad-log-job-label/13 is an earlier
  run whose poller reading was wrong.
- R6: A failing sidecar may take Alloy down with it. A prestart sidecar that
  fails to pull blocks Alloy from starting, and under the default restart
  policy a task that fails twice in 30 minutes fails the allocation, which a
  system job does not replace. The plan answers it in the jobspec, checked by
  O2's tests: a poststart sidecar Alloy does not wait for, and
  `restart { mode = "delay" }` on the sidecar. Settled by
  spike:nomad-log-job-label/16: a sidecar that crashes restarts with a delay
  and Alloy keeps running, but a sidecar whose image fails to pull fails the
  allocation regardless. So the apply pulls the pinned image on all five nodes
  first and O3 checks all five allocs after it. spike:nomad-log-job-label/15
  is an earlier run of the same check whose status printer failed. Before the
  poller's first write the file is missing, discovery.file serves no targets,
  and lines ship unlabelled for that moment.
- R5: An agent restart for the `extra_labels` rollout may not keep running
  tasks. spike:nomad-log-job-label/4 exited 1 because the dash backend
  restarted; spike:nomad-log-job-label/7 checked the narrowed claim against
  the recorded runs and exited 0. Settled by both and by the rollout on
  2026-12-11: every task survived, except embark and the dash backend, which
  restart on every agent restart through their own templates. Redis was not
  touched.
