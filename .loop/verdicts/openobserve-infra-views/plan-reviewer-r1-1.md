---
type: verdict
title: 'Verdict: openobserve-infra-views plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-infra-views: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T20:20:53+00:00'
slug: openobserve-infra-views
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works. Spike 8 shows that a contrib collector with only `host_metrics`, host networking and `/` read-only at `/hostfs` fills the Hosts page with six streams, and the token reuse through a second `terraform_data` matches how the mint script behaves. One premise breaks the plan as written. The job's memory sizing counts on `memory_max` headroom, but oversubscription is off on this cluster, so the collector gets a hard 96 MiB cgroup while its measured startup RSS reaches about 200 MiB.

## Checked

- Spikes 1, 2, 3 and 8: README outcomes, run.json, and the RSS samples in spike 8's stdout (204 MiB at 30 s, 132 at 60 s, 140 at 90 s, VmHWM 198.7 MiB). They settle R1, R2, R4 (index digest) and R5 under docker.
- R3 (podman): checked after the apply by O2's row. Rootful podman defaults bind volumes to rbind, so `/hostfs/proc` and `/hostfs/sys` should be filled. The worst case is a jobspec tweak, which does not break the plan.
- `deployments/infrastructure/services/alloy.hcl` and `services.tf`: the token template, the `secrets/` path and `change_mode = "restart"` can be copied as the plan describes.
- `scripts/openobserve_mint_ingest_token.sh`: it finds an existing token by name and patches it into the given path without minting, so a second `terraform_data` with name `alloy` reuses the value.
- `deployments/infrastructure/secrets.tf`: `alloy_openobserve` already has the placeholder shape (`disable_read`, `ignore_changes`) the plan copies. The per-job KV prefix rule is confirmed in comments throughout secrets.tf and machine_roles.tf.
- Memory: `embark.hcl`, `.okf/nodes/orangepi4a.md`, `.okf/nodes/jetson-orin-nano.md` and `.okf/components/hermes.md` all record that oversubscription is off and that `memory` is the enforced cgroup limit.
- 2.0 facts: P1/P2, G1/G2, O1 (support, needs none) and O2 (behaviour, needs O1) match the prose. The touches cover the files the prose changes.

## Findings

- p1 (premise, blocking): `memory = 96` with `memory_max = 256` gives a hard 96 MiB cgroup, because the scheduler zeroes `memory_max` when oversubscription is off. The collector's RSS stays above 96 MiB for about the first two minutes (198.7 MiB peak), so it is likely OOM-killed on start and restart-loops on every node, and Infra > Hosts stays empty. R4's claim that it fits like Alloy's 128 is also wrong, because the reservation is added on top of Alloy's. Fix it in one of two ways. Size `memory` above the startup peak and check that orangepi4a and radxa have room. Or bound the collector with GOMEMLIMIT or a memory_limiter processor and prove it with a spike under a hard cap. The spike question is in the finding.

## Notes

- After a wipe of `openobserve_data`, the two `terraform_data` blocks that use token name `alloy` can run in parallel. Both find no token and both POST, and the second gets 400, which fails the apply until it is rerun. A `depends_on` from the new block to `terraform_data.openobserve_alloy_token` avoids this. The builder can settle it.
- The eval has 0 rows, although both outcomes carry checked-by text.
