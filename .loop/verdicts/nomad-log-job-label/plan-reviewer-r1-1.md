---
type: verdict
title: 'Verdict: nomad-log-job-label plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of nomad-log-job-label: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T09:00:59+00:00'
slug: nomad-log-job-label
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Every listed risk has spike evidence that answers it, and the Problems, Goals and Outcomes match the prose. One fact contradicts another: the done-check for O3 needs labels on three oauth2-proxy containers. Under the gradual coverage the operator chose, those containers will not have labels after the rollout. Fix the check, or name the restart, and the plan can go ahead.

## Checked

- R1: spike 6 (live radxa, podman 4.9.3) shows the driver writes `com.hashicorp.nomad.*` labels and `discovery.docker` reads them. Spike 3 covers podman 3.4.4 locally: a labelled container listed through the proxy with alloc_id and job_name. The remaining gap is small, and the plan gives it to the builder.
- R2 and R4: spike 1 shows that changing a target's labels replays the file. Spike 2 ran the real glob and relabel rules on Alloy v1.19.2 with `loki.enrich` inserted after the source. The result: same positions keys and offsets, 0 lines re-sent, unmatched lines pass undelayed, and `nomad_job` reaches OTLP attributes. The plan leaves `local.file_match`/`discovery.relabel "nomad_alloc"` unchanged, which I confirmed against `deployments/infrastructure/services/alloy.hcl`.
- R3: spikes 4 and 7 back the claim that an agent restart keeps tasks (17 of 18 kept their containers, and the dash backend restarted only because of its template change_mode) and that only recreated containers carry the labels.
- R5: spikes 3 and 5 back running as root, the `networks` path with the version prefix, the refusals, the free port and the root-only socket. Spike 3 ran the proxy and Alloy in a shared netns. Alloy runs with `network_mode = "host"`, so the proxy job must also use host networking to make 127.0.0.1:2375 reachable. That is an implementation detail the builder will meet.
- Network modes: most podman tasks use `network_mode = "host"`, as in the spike-6 target. Redis uses the default bridge. seaweedfs's `network_mode = "task:receiver"` task may yield no docker target, and then its lines ship without `nomad_job`. The plan's fallback covers that, so it does not break anything.
- Server and client templates both have the podman plugin block and the `Restart nomad` notify.
- 2.0 facts: O1/O2 are support and cannot ship alone. O3 is the behaviour and needs both. O4 is docs and needs O3. Each fixes matches its problem, and the touches cover the files the prose names.

## Findings

- p1: The O3 check and the stated outcome rely on all three oauth2-proxy jobs carrying `nomad_job` right after the rollout. Spike 4 and the gradual-coverage decision mean they will not until they are recreated, and nothing in the apply recreates them. As written, the builder either cannot meet the check or must force restarts the plan rules out. The plan needs to state which way it goes.

## Notes

The socket-proxy choice changes the cluster's architecture: a new privileged system job brokers Docker API access. It may meet the repo's bar for a decision record. That is not a plan risk.
