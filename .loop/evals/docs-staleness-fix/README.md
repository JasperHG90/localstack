---
type: eval
title: 'Eval: docs-staleness-fix'
description: 'Definition of done for docs-staleness-fix: 16 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-13T19:25:31+00:00'
slug: docs-staleness-fix
signoff:
  signer: delegated:jasperginn@gmail.com/docs-staleness-fix-driver
  hash: dce8e7cba09e988ec6121c1f7d4b1f0b5b19b2a3e88ea12f668ffc7bcc5b8fbf
  at: '2026-12-13T19:25:31+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: No page places otel-postgres on jetson-orin-nano: the observability-pipeline placement table, the placement.md jetson row and the jetson-orin-nano node page all leave it out.
  Fails when: the observability-pipeline otel-postgres row names jetson-orin-nano, the placement.md jetson-orin-nano row lists otel-postgres, or jetson-orin-nano.md mentions otel-postgres
- r2: No concept, doc or README cites the nonexistent alert-rules.yaml or the single-file ci-tailscale-access plan path.
  Fails when: any page outside .okf/decisions and .okf/log.md names alert-rules.yaml or .loop/plans/ci-tailscale-access.md
- r3: No page says the applications init, destroy or state_rm recipes lack a shebang or lose the session.
  Fails when: a page outside .okf/decisions still says those recipes have no shebang or run without the localstack env exports
- r4: No page says three jobs run an oauth2-proxy task, and the services.tf comment no longer says OpenObserve's oauth2-proxy runs on orangepi4a.
  Fails when: a page names three oauth2-proxy tasks, or deployments/applications/services.tf still says 'oauth2-proxy runs on this node'
- r5: SeaweedFS is described with seven buckets, in its concept and in the generated components index.
  Fails when: any concept or index outside .okf/decisions says eight buckets, or seaweedfs.md does not say seven
- r6: Both built proposals carry status deprecated, the status the bundle gives a built proposal, and neither is set to stable by hand.
  Fails when: postgres-dynamic-credentials.md or vault-login-mfa.md has a status other than deprecated
- r7: Every node page and placement.md name otel-hostmetrics as a system job beside node-exporter and alloy.
  Fails when: any of firebat, orangepi4a, jetson-orin-nano, ubuntu, radxa-dragon-q6a or placement.md does not mention otel-hostmetrics
- r8: The fulladmin group is listed where groups are listed: cluster-roles single-purpose groups, the vault-human-auth identity.tf row, and the vault-identity pieces and membership tables.
  Fails when: cluster-roles.md, the identity.tf row of vault-human-auth.md, or vault-identity.md does not name fulladmin
- r9: The root README and docs/README.md name the bifrost-agent action; the root README also names Dex, OpenFGA, otel-hostmetrics, otel-postgres, openobserve-watcher and the kmctl-check and drawio-export hooks.
  Fails when: the README CI row or docs/README.md lacks bifrost-agent, or README.md lacks any of the other names
- r10: deployment-layers.md names resources instead of drifting identity.tf, machine_roles.tf and database.tf line numbers, lists alloy_nomad_allocs, the Prometheus token patch, and the otel-postgres, openfga and dex jobs.
  Fails when: deployment-layers.md cites identity.tf:, machine_roles.tf: or database.tf: line numbers, or lacks alloy_nomad_allocs, openobserve_prometheus_token, otel-postgres, openfga or dex
- r11: The concept counts in .okf/index.md match the number of concepts in each section folder.
  Fails when: a section line's (N concepts) differs from the count of .md files other than index.md in that folder
- r12: Built or fixed things read as such: no concept waits on openobserve-ci-ingest, and dash, registry-ui and nats no longer say their reference pages are still wrong.
  Fails when: a concept says 'until `openobserve-ci-ingest` lands' or 'will route CI ingest', or dash.md, registry-ui.md or nats.md still claims its reference page is wrong
- r13: Removed parts are gone from the READMEs and docs named: ov_retrieval and ov-retrieval in the OpenViking README, the infrastructure-root ScrapeJobMissing, the hermes .46 leftover, and the Vault-then-OpenObserve double login.
  Fails when: applications/openviking/README.md names ov_retrieval or lists ov-retrieval in the image, driftwatch's README or concept puts ScrapeJobMissing in the infrastructure root, hermes.md keeps its Leftovers section, radxa says .46 reaches 8642, or the retrieval-quality how-to asks for OpenObserve's own login after a Vault login
- r14: The edge C4 diagram no longer calls OpenObserve a trace store, and its exported PNG is in sync.
  Fails when: edge.drawio still says 'Trace store', or the drawio-export hook reports the PNG out of date
- r15: kmctl check passes on the bundle and docs after the edits, with every generated index up to date.
  Fails when: kmctl check reports any error, or its --fix run rewrites an index
- r16 (judgment): Each of the 69 findings was rechecked against the current code and either fixed in the text or skipped with a stated reason; no .okf/decisions record and no generated index was edited by hand; every changed line traces to a finding.
  Fails when: a finding is neither fixed nor skipped with a reason, a decision record changed, or a changed line traces to no finding
