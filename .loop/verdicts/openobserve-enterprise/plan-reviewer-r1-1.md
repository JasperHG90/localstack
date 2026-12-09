---
type: verdict
title: 'Verdict: openobserve-enterprise plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-enterprise: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T09:04:41+00:00'
slug: openobserve-enterprise
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break the narrowed plan. Spikes 6 and 8 answer both listed risks, and the gaps they name (losing `openobserve_data` while Postgres keeps the store, and S3 reads after the swap) are stated in the plan, with O1's live check covering the second. The Problems, Goals and Outcomes match the prose. Nothing in the plan still depends on the Dex work that moved to `openobserve-dex-signin`.

## Checked

- Spike 6 (Outcome, 50/50 checks): OpenFGA v1.23.0 on Postgres 16, one store and one model across restarts of OpenObserve, of OpenFGA, and of both. Viewer and custom-role bindings held, with 200 on traces search and 403 on DELETE stream, POST users and PUT role. This answers risk 1.
- Spike 8 (Outcome, 19/19): the Enterprise image with a new OpenFGA started on data the open-source build wrote. Root and a second admin kept their roles, the old spans were still found, and the `alloy` token still ingested and still got 401 on search. This answers risk 2 for local disk. The S3 gap is stated.
- Spikes 1, 2, 7 and 9 back the image, no-license and telemetry claims in prose items 1 to 3: arm64 multi-arch on ECR, `o2cr.ai` refusing anonymous pulls, no license 403, OpenFGA required or the process panics, the telemetry fields, and `ZO_TELEMETRY=false` being honored. The plan turns telemetry on on purpose and leaves acceptance to a draft decision record, which matches spike 9's finding that whether the EULA requires telemetry is a contract question.
- Repo claims: `deployments/applications/services/openobserve.hcl` sets `ZO_TELEMETRY = "false"`, uses host networking and pins orangepi4a. `database.tf` has the `roles`/`databases` locals that a new `openfga` entry fits into. `secrets.tf` holds `default/bifrost/db` in the same shape the plan names for `default/openfga/postgres`, and comments there say the nomad-workloads role grants each job read on `default/<job>/*`, so no Vault policy change in the infrastructure root is needed. Postgres on firebat allows 5432 from 192.168.0.0/16, so orangepi4a can reach it. No job on orangepi4a uses 8080, 8081 or 2112 (bifrost's 8080 runs on radxa). That supports the one-apply claim.
- Facts against prose: P1 is one cause (a single admin role). O1 is support, because the image without OpenFGA does not give enforced roles (spike 5: roles answer 500 without OpenFGA). O2 is the behaviour that fixes P1 and needs O1. O3 is docs and needs O2. The touches cover the prose: the jobspec, the decision record, database.tf, secrets.tf, services.tf, the new openfga jobspec and its test, and the memory figure recorded in `.okf/components/openobserve.md` under O3.
- Dex dependence: the only remaining mention is item 5's memory headroom for Dex, which is planning slack, not a dependency. Spikes 3, 4, 5, 10 and 11 (Dex) are no longer cited. oauth2-proxy and native login stay as they are, and spike 8 shows root's native `/auth/login` still answers 200.

## Findings

None.

## Notes

These are for the build, not findings.
- `nomad_job.openobserve` uses `detach = false`. With `O2_OPENFGA_ENABLED`, OpenObserve panics if OpenFGA is not up yet, so registering it first could fail the deployment inside the healthy deadline and fail the apply. Give it a `depends_on` on the OpenFGA job, which should also wait for health. After a node reboot, Nomad's restart policy covers the same race.
- OpenFGA binds its HTTP, gRPC, metrics (2112) and playground (3000) listeners on 0.0.0.0 by default. The 127.0.0.1 test should cover every listener, or turn the playground off.
