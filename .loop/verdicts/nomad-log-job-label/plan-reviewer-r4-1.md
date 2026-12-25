---
type: verdict
title: 'Verdict: nomad-log-job-label plan-reviewer round 4'
description: 'plan-reviewer verdict for round 4 of nomad-log-job-label: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T10:51:32+00:00'
slug: nomad-log-job-label
pass: plan-reviewer
round: 4
body_schema: verdict/1
---

## Summary

No open risk could break this plan. The four round-3 changes each answer their finding with evidence. Spike 16 shows a poststart sidecar with `restart { mode = "delay" }` crashing over and over while the main task and the alloc keep running. Spike 14 backs the 20 MB poller limit with a 14.0 MiB peak at five times jetson's alloc count under a hard 16 MB limit. Alloy's 108 MB with GOMEMLIMIT=92MiB is tight but holds against the figures, which put live heap at about half of 92 MiB. The pull-failure gap is the same one every system-job image already has at apply time, and the pre-pull narrows it. Problems, Goals and Outcomes match the prose.

## Checked

- Spike 16: README, stdout, job file. The crash group kept alloc and main running for 150 s through 5 sidecar restarts, past the 1m interval. The pull group failed the alloc on a missing tag, with "Error was unrecoverable". The sidecar there used `python@sha256:758d…`, the plan's digest. That digest was pulled on jetson (podman 3.4.4), so a name@digest reference works on 3.4.4. Spike 9 used the same reference.
- The pre-pull answer. Alloy's own image (`grafana/alloy:v1.19.2`) and otel-hostmetrics (a digest-pinned system job) already carry the same failure if a pull fails at apply time. The sidecar adds no new kind of failure. Nothing in bootstrap/ or deployments/ prunes images, so after the apply a reboot or a restart finds the image cached. A failed pull can only happen at a future job change, which is also when the existing images get pulled.
- Spike 14: stdout and memory_evidence.sh. No Alloy OOM in 7 days on any node. Next GC target is 56 to 85 MiB, which with GOGC=100 puts live heap at about 28 to 43 MiB. Against spike 12's RssAnon (84 MB on jetson, 82 MB on radxa, about 80 MiB), GOMEMLIMIT=92MiB leaves about 10 MiB above today's runtime footprint. The runtime's overhead beyond the heap is about 19 MiB on jetson (82 minus 63), so under the limit the heap goal is about 73 MiB. That is still well above live heap, so the GC works harder but does not spiral. The 16 MiB between 92 and 108 holds file pages, which the kernel can reclaim.
- Poller: cgroup memory.peak 14.66 MB (14.0 MiB) under a 16m no-swap limit, OOMKilled=false, 300 targets written. 20 MB is enough.
- alloy.hcl and services.tf: alloy.hcl goes through `templatefile` (services.tf:814). It has one task, cpu 200, memory 128, memory_max 256, and no restart block. The column-0 heredoc and the byte-for-byte render test cover the Python-in-template trap.
- 2.0 facts. O1 → O2 → O3 → O4 needs are right. O5 stands alone as a behaviour. Each fixes points at the right problem. The touches cover what the prose changes, including the resource split and the memory_max removal in alloy.hcl. The pre-pull and the five-alloc check sit in O3's checked by, which is where the change ships.

## Findings

- p1: resolved in round 3.
- p2: resolved. Poststart with restart mode delay is proven by spike 16. 20 MB sits above a 5x-load peak. The pull-failure case is handled by the pre-pull and the five-alloc check after the apply.
- p3: resolved. The 7-day OOM history, the Go runtime figures and GOMEMLIMIT together back 108 MB.
- p4: resolved. The poller's CPU comes out of Alloy's share, and the totals stay 128 and 200.
- p5: resolved. The script sits at column 0, and a byte-for-byte render test checks it.
- p6: resolved. O5 is a behaviour, kept whole under the operator's grant.

## Notes

- Alloy's margin is smaller than before: about 10 MiB of GOMEMLIMIT headroom over today's anonymous memory on jetson and radxa. If Alloy hits trouble, it will show as more GC CPU or more file-page refaults, and only after that as an OOM. Repeated OOMs would fail the alloc, and nothing replaces a failed system alloc. A cheap watch: about a day after the apply, check the alloy task's restart count and the kernel log for OOM kills on all five nodes. Building can add this to O3's checks. It does not need another plan round.
- If the pre-pull runs as a non-root user, the image lands in that user's rootless storage, not the store the driver reads. It still proves the registry is reachable, but the apply pulls again. Pull as the user the podman driver's socket runs as.
- As noted in round 3, the sidecar is a new privileged reader of the Nomad API, which may meet the decision-record bar at build time.
