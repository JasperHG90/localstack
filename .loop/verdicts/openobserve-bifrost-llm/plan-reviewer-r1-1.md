---
type: verdict
title: 'Verdict: openobserve-bifrost-llm plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-bifrost-llm: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T09:27:53+00:00'
slug: openobserve-bifrost-llm
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The revised approach holds up. Running the agent as its own job on jetson-orin-nano, with a hard 1100 MiB cap, the plan's env, and secrets from Vault under each job's prefix, is backed by spike 8 and by the repo. One facts problem stops a pass: O1's `checked_by` and `touches` describe O2's work (p1). It is a small revision.

## Checked

- Risks. R1, R3 and R4 are accepted by the operator in the ticket's `accepted_risks`. R2 is settled for v1.2.0 by spike 8, which showed `/v1/chat/completions`, a Bearer key and body model `ollama/deepseek-v4.1-flash`, on top of spike 2's check against Bifrost. R5 is settled by spikes 1, 3 and 4, with the 2-tool limit stated. Spike 7 tested the wrong image and the plan says so. Spike 8 reran everything on the v1.2.0 index with the plan's env: 12/12, 920 MiB peak under the 1100m cap, default seccomp, and egress limited to the gateway, OpenObserve, loopback and npm.
- Room on jetson. Nomad's figure in spike 8 is 1155 MB and 5368 MHz unallocated. The node page warns that Nomad's numbers on this host do not match the box, because the GPU shares memory and embark's commit 528ef7f found the host baseline near 1019 MB. So I ran a read-only Prometheus query: MemAvailable on jetson is 3847 MiB now, and its 7-day minimum is 2389 MiB. Both are well above the 1100 MiB cap, so the physical-memory risk does not break the plan.
- Env-var claims, against the v1.2.0 source in src/config/settings.py: `O2_AI_PORT` (default 8000), `O2_REQUIRE_INTERNAL_SECRET`, `internal_api_secret`, `O2_OPENCODE_GUARD_BANNER_TIMEOUT`, `O2_TITLE_GENERATION_ENABLED`, `O2_OPENCODE_BASH_SANDBOX` and `O2_DOCS_URL` all exist. `O2_OPENCODE_AUTO_UPGRADE` is off by default. The internal callback URL comes from the port (`127.0.0.1:<port>`), so with `O2_AI_PORT=8004` the agent never dials embark's 8000 on the shared host network. The managed opencode server gets a random per-process password, so 127.0.0.1:4096 on the host network is not open.
- Repo claims. Firewall: the `openobserve` entry admits .46 to 5080 and the `bifrost` entry admits 192.168.0.0/16 to 8080. Nothing in either root uses port 8004. The nomad-workloads policy grants `secret/data/<ns>/<job_id>/*`, which matches the two-copy secret layout. Jetson jobs already use `vault {}` with templates and Podman `network_mode = "host"` (openobserve-watcher, embark). `kmctl_ci` is a named-model virtual key the new key can copy. The other app jobs use `detach = false`, which is why a separate job keeps OpenObserve's own deploy safe.
- 2.0 facts. P1/P2, G1/G2 and O2/O3 match the prose. O2 is a behaviour that ships alone once O1 lands. O3 waits on O2 for the live egress capture. O2's touches cover the new jobspec, openobserve.hcl, services.tf (job and firewall) and its test file. O1 does not match (p1).

## Findings

- p1 (premise): O1's `checked_by` says `terraform plan` shows 'the two job updates', but O1 changes no job. The agent job is an add and the openobserve.hcl change is O2's. O1's check also relies on `cli/tests/test_openobserve.py`, which its `touches` omit. plan.split reads these facts. A split-out O1 ticket would fail its own check and leave out a file it edits. Fix: O1's plan check should show only the key, the password and the KV writes, and its touches should add `cli/tests/test_openobserve.py`.

## Notes

These are for the build, not for the plan. First deploy pulls a 586 MiB compressed image, then runs npm installs and an opencode start that may take minutes on jetson, inside a 300 s guard window. The new `nomad_job` should get an update block (`healthy_deadline`, `progress_deadline`) long enough for that, or `terraform apply` will fail on a healthy agent. R1's text still describes orangepi4a, but the operator accepted it with the move recorded.
