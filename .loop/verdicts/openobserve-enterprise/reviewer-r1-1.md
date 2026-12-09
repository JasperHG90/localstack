---
type: verdict
title: 'Verdict: openobserve-enterprise reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-enterprise: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T09:25:11+00:00'
slug: openobserve-enterprise
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. OpenObserve moves to the Enterprise image, pinned by tag and index digest, with telemetry on and OpenFGA on loopback. OpenFGA runs on Postgres with a prestart migrate. The applications root registers OpenObserve only after OpenFGA's deployment is healthy, and the draft ADR 0045 names what the telemetry sends. Every gate and row command passes when I run it myself. One nit remains: a prose line that is not wrapped.

## Checked

- Gates: `gate_stamp` was denied to me by the session's permission classifier, so I ran the row commands by hand in the worktree. r1 `-k 'image or telemetry or openfga'`: 3 passed. r2 `tests/test_openfga.py`: passes, with 45 passed across both test files. r3 `-k 'database or secret or order'`: 3 passed. r4: the grep found ZO_TELEMETRY in .okf/decisions, `kmctl check` printed "all checks passed", all `just pre_commit` hooks passed (terraform validate, nomad fmt and draw.io export among them), and the full CLI suite gave 928 passed.
- Digests: I asked the registries directly. Docker Hub returns `sha256:2a1b4ef9...cf02` for openfga/openfga:v1.23.0, a manifest list with linux/amd64 and linux/arm64. public.ecr.aws returns `sha256:fd5a9d28...ffcc` for openobserve-enterprise:v1.2.0, which matches spike 1.
- Health check address: Nomad's `checkRegs` (command/agent/consul/service_client.go) sets the check's address mode to auto when `service.Address` is set, so the HTTP check targets 127.0.0.1:8080. The check runs from the host's Consul agent, and OpenFGA uses host networking, so it can reach the loopback listener. A service job with no update block gets Nomad's default update strategy (health_check = checks), so `detach = false` waits for a real deployment health result.
- Template: `{{- with }}` and `{{- end }}` trim only the newline before them, which renders `OPENFGA_DATASTORE_ENGINE=postgres\nOPENFGA_DATASTORE_URI=...\n`. Those are valid env lines. `random_password` has `special = false`, so the password needs no URI escaping.
- Ports: no other job on orangepi4a claims 8080, 8081 or 2112. SeaweedFS's volume server listens on 8080, but inside the receiver's own network namespace, not the host's. Bifrost's 8080 is on radxa.
- Reachability: firebat's firewall admits 192.168.0.0/16 on 5432. The Nomad workload policy grants `secret/data/<namespace>/<job_id>/*`, which covers `default/openfga/postgres` for job openfga. `data.consul_service.postgres` already exists.
- Eval rows: the r1 to r3 tests check each `fails_when` clause. Listeners must fullmatch `127.0.0.1:port`, the playground must be "false", the engine must be postgres with a templated URI, migrate must be a prestart task with no sidecar, no `user:pass@` literal may appear, and the tests read detach, depends_on, the DB and role, and the KV path. r5 is a judgment row for after apply and is not due yet.
- Consistency: the component, node, placement, C4 page, diagram (I looked at the PNG) and summary all describe Enterprise with OpenFGA. The how-to never mentioned the open-source build, so it needed no change. Accepted ADR 0043 was left as written. The new .tf blocks go in database.tf, secrets.tf and services.tf, following terraform-file-layout. The comments record reasons and stay within minimal-comments.

## Findings

- f1 (nit, not blocking): `.okf/components/openobserve.md` line 164, from the rewritten "It uses a token rather than a user..." paragraph, is 116 characters of prose and was not rewrapped to 80.

## Notes

The OpenFGA reservation (192 MB) and both images' resident memory are still unmeasured. That is expected: the plan has the build record them after apply under r5.
