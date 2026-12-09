---
type: verdict
title: 'Verdict: openobserve-alloy-traces plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of openobserve-alloy-traces: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-08T21:15:30+00:00'
slug: openobserve-alloy-traces
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round 1 findings are resolved and nothing new could break the plan. O1 now creates `cli/tests/test_alloy.py` and O4 touches it as an existing file. O2 and O3 touch and are checked by the existing `cli/tests/test_openobserve.py`. The mint now runs on every apply, which is idempotent and covers a wiped volume, and it waits for `/healthz` first. Problems, Goals and Outcomes still match the prose.

## Checked

- p1: `cli/tests/test_alloy.py` does not exist yet, so `new:` on O1 is right. `cli/tests/test_openobserve.py` exists, so the plain path on O2 and O3 is right. O4 needs O1, so the file exists by the time O4 builds.
- p2: a `timestamp()` trigger has a precedent in the infrastructure root (`deployments/infrastructure/services.tf:495-501`, the ufw `always_run`). `null_resource.bifrost_ready` exists at `deployments/applications/services.tf:845` as the model for the bounded wait. A rerun lists the existing `alloy` token and patches the same value, so running every apply is safe. A wiped `openobserve_data` volume gets a fresh token on the next apply.
- Hardening note adopted: the `secrets/` destination with a file read inside the container has precedents in driftwatch, dash and bifrost. Alloy runs under the podman driver (`alloy.hcl:27`), which mounts the task's `secrets/` dir like the other podman jobs do.
- The root password is already in Vault at `default/openobserve/root` (`deployments/applications/secrets.tf:379`), so the provisioner has a source for it in the same file.
- Problems, Goals and Outcomes: P1 goes to O4 (behaviour), P2 to O1 and O2, P3 to O3. O4 needs O1, O2 and O3 for its live check. O5 needs O4. Touches cover every file the prose says changes: infra `secrets.tf`, infra `services.tf` and `alloy.hcl`, apps `secrets.tf` and `services.tf`.

## Findings

- p1: resolved. The touches now put each test file in the outcome that creates or checks it.
- p2: resolved. The mint runs every apply and waits for `/healthz` with a bounded retry.

## Notes

- `nomad_job.openobserve` keeps the default `detach = true`. Right after a re-register, `/healthz` may still answer from the old alloc. Both allocs share the data volume, so the token list is the same either way. At worst a POST hits a stopping instance and the apply fails, and a rerun fixes it. The builder can make the `terraform_data` depend on `nomad_job.openobserve`, or set `detach = false` as bifrost does. That is a build detail, not a risk to the plan.
