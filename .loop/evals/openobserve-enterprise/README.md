---
type: eval
title: 'Eval: openobserve-enterprise'
description: 'Definition of done for openobserve-enterprise: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T09:05:57+00:00'
slug: openobserve-enterprise
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus-5.5
  hash: 57c1580f13cadd8bd1521a67261b279fc99e97dea15279cd95bad90c4de2ef29
  at: '2026-12-09T09:05:57+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: OpenObserve's jobspec runs public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0 pinned by tag and index digest, sets ZO_TELEMETRY = "true", and enables OpenFGA with O2_OPENFGA_ENABLED and an O2_OPENFGA_BASE_URL on 127.0.0.1
  Fails when: the image is not the ECR enterprise path, lacks the tag or the @sha256 digest, ZO_TELEMETRY is not "true", O2_OPENFGA_ENABLED is not true, or the OpenFGA base URL points anywhere but 127.0.0.1
- r2: the OpenFGA job runs on orangepi4a with host networking, binds its HTTP, gRPC and metrics listeners to 127.0.0.1 with the playground off, uses the postgres datastore with credentials rendered from Vault KV default/openfga/postgres, and runs openfga migrate in a prestart task
  Fails when: any of the HTTP, gRPC or metrics listeners binds an address other than 127.0.0.1, the playground is enabled, the datastore engine is not postgres, a datastore URI or password appears as a literal in openfga.hcl or a .tf file, or no prestart task runs openfga migrate
- r3: the applications root creates Postgres database and role openfga, writes its credentials to KV default/openfga/postgres, and registers the OpenObserve job only after the OpenFGA job is healthy
  Fails when: database.tf has no openfga database or role, secrets.tf has no default/openfga/postgres write, nomad_job.openfga does not set detach = false, or nomad_job.openobserve does not depend on nomad_job.openfga
- r4: a draft decision record accepts the Enterprise EULA and its telemetry, naming what the track events send, and the knowledge bundle, C4 diagram and docs describe OpenObserve on Enterprise with OpenFGA; repo hooks and the CLI suite pass
  Fails when: no record under .okf/decisions/ mentions ZO_TELEMETRY, kmctl check fails, just pre_commit fails, or the CLI suite fails
- r5 (judgment): after the applications apply: /config reports build_type enterprise; root logs in with Basic auth and finds traces ingested before the swap; Alloy's KV token gets 200 on an OTLP POST and 401 on _search; a user with the built-in viewer role gets 200 on _search?type=traces and 403 on DELETE stream, POST users and PUT role, and still does after restarting OpenFGA and then OpenObserve; OpenFGA keeps one store; the Enterprise image's resident memory is recorded in .okf/components/openobserve.md
  Fails when: build_type is not enterprise, root cannot log in or cannot see earlier traces, the Alloy token stops ingesting or can search, the viewer can delete a stream or manage users or roles, the viewer's access changes after either restart, OpenFGA has a second store, or the memory figure is missing
