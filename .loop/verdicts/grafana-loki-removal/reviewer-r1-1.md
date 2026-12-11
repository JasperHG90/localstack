---
type: verdict
title: 'Verdict: grafana-loki-removal reviewer round 1'
description: 'reviewer verdict for round 1 of grafana-loki-removal: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:12:53+00:00'
slug: grafana-loki-removal
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The removal is correct and complete. Every Grafana resource is gone from both roots, the token moved to `default/alerting/telegram`, and the dash and frontend name no Grafana. The frozen parity fixture matches `main` exactly. The live state matches r6. Two docs pages still say false things, f1 and f2, and both are plain text fixes that do not need another review round, so the label is fix.

## Checked

- Gates: I ran `gate_stamp grafana-loki-removal` myself and it came back green (fingerprint dc4f87a4...). pre_commit passed, cli_tests passed, r1 passed 7 tests, r2 passed 7, r3 passed 4 and r4 passed 440. The dash backend suite passed 76 (`uv run --directory applications/dash/backend pytest -q`). `kmctl check` passed with one warning: ADR 0052 is 512 words, over the 500-word cap.
- r1: `test_grafana_removed.py -k infrastructure` checks both roots for any grafana resource, data or ephemeral block, `nomad_job.grafana`, `services/grafana` and a firewall entry. It also checks that the jobspec and the folder are deleted, that the OIDC client is gone, that haproxy.hcl names no grafana, and that both variables are gone from variables.tf and the tfvars example. Each check fails if its piece comes back.
- r2: the ephemeral read is matched by its block and must use the new path and feed `bot_token`. services.tf must contain the new path. A scan over every .tf, .hcl, .json and .example file under deployments refuses the old path. The watcher test pins `alert_bot_telegram` to `default/alerting/telegram`. This asserts what fails_when describes.
- r3: the tests check that tiles.json and index.html have no grafana in any case, that the alerting tile watches only `openobserve` and links to OpenObserve, and that the frontend tag is above 0.3.0. That matches fails_when.
- r4 and choice (a): I rebuilt every rule's group, `for`, severity, component, summary and description, and every dashboard's prometheus and loki panel titles, from the Grafana files at the merge base. The result equals `cli/tests/fixtures/grafana_parity.json`: 35 rules, 13 dashboards, no diffs. The parity tests read only the fixture. test_observability_s3_clients now checks ScrapeJobMissing, SeaweedFSDown and SeaweedFSDiskError in cluster-health.json and that the OpenObserve seaweedfs dashboard exists.
- Terraform and jobspec diff, read in full. The oidc.tf provider list, secrets.tf, services.tf (volume, firewall, job), the haproxy ACL and backend, variables.tf and the tfvars example all drop only Grafana pieces. The new comments are accurate. Prometheus does scrape tempo at 192.168.2.47:3200. HAProxy has no tempo backend, so dropping it from the 3200 comment is right. Hermes does ask for the `email` scope (`HERMES_DASHBOARD_OIDC_SCOPES = "openid email"`). The openviking.hcl comments now point at OpenVikingDown and OpenVikingNotReady in cluster-health.json, and both exist. cluster-overview.json drops grafana from one job regex.
- Choice (b): Tempo's three alerts have no twin. The plan, ADR 0052, monitoring.md and observability-pipeline.md all say so. Accepted.
- Choice (c): the tempo.hcl edit sits inside an embedded config string, so a new allocation is expected. The evidence log records v3 to v4 with tempo running.
- Choice (d): machine_roles.tf:113 is a `#` comment inside the nomad ACL `rules_hcl` heredoc. `.claude/rules/terraform-file-layout.md` says to leave stale text inside a heredoc rather than rewrite the policy. Accepted.
- Choice (e): the openobserve tile test now asserts `Alloy` in `connect.protocol`. That matches the tile text, which sends producers to the Alloy on their own node. The suite passes.
- Choice (f): the three retrieval-quality alert descriptions now say "the Retrieval Quality dashboard" instead of the dead Grafana path. The parity test still passes.
- Choice (g), the docs and .okf sweep. I read the diffs for ubuntu.md, monitoring.md, observability-pipeline.md, retrieval-quality-canary.md, retrieval-quality.md, python-observability.md, the send-traces, reach-prometheus and respond-to-alert how-tos, both drawio files and ADR 0052. Claims I checked against code:
  - PrometheusDown uses `absent_over_time(up{job="prometheus"}[5m])`, so the ubuntu.md "if ubuntu goes down" text holds.
  - OpenObserve retention is 30 days (`ZO_COMPACT_DATA_RETENTION_DAYS`).
  - openviking-traces opens on 24h.
  - The 4+4 job count in observability-pipeline.md matches its table.
  - The drawio files drop the Grafana node and its edges and add OpenObserve to Telegram.
  - Every remaining grafana mention in docs/ and .okf/ is history, a quote in a proposal, or an image or URL name.
- The two Grafana sign-in how-tos are deleted and the indexes are regenerated.
- r6, re-checked live and read-only:
  - `nomad job status grafana` returns 404.
  - `vault kv list default/grafana` finds no value.
  - The bot token reads from `default/alerting/telegram`.
  - `https://grafana.lab.orangecluster.nl/` returns 503.
  - The dash `/api/status` body has no grafana, the alerting tile shows openobserve up, and every tile is up.
  - `ufw status | grep 3000` on ubuntu is empty.
  - I did not send a Telegram message. The evidence log records `{"ok": true}` (message_id 125) from the new path.
- r5: ADR 0052 is a draft. It records the removal without a soak, OpenObserve as the only dashboard and alert UI, and Loki waiting for `loki-removal`. No current-state docs/ or .okf/ page sends the reader to Grafana or the old token path. f1 is under applications/, not docs/ or .okf/.

## Findings

- f1 (docs, not blocking): applications/driftwatch/README.md lines 8-10 still point at the deleted `deployments/infrastructure/services/grafana/alert-rules.yaml` and at the Grafana path `/d/localstack-retrieval-quality`. The fix is to point at `deployments/applications/openobserve/alerts/retrieval-quality.json` and at OpenObserve's "Retrieval Quality" dashboard. The plan's outcome check, `grep -ril grafana ... applications`, flags this file.
- f2 (docs, not blocking): retrieval-quality-canary.md swapped the Grafana zero-result panels for "OpenViking's zero-result counter, `openviking_retrieval_zero_result_total`". OpenViking exports no live series by that name: spike openobserve-service-dashboards/1 found none, and the OpenObserve openviking.json description leaves the zero-result panels out for that reason. Say that nothing in the cluster measures zero-result retrievals today, or drop the metric name.

## Notes

- applications/dash/backend/tests/test_status.py still uses `grafana` as a made-up tile name in unit fixtures. It is harmless test data, but it will show up in the plan's grep. Renaming it is optional.
- The intro of docs/how-to/respond-to-a-retrieval-quality-alert.md has a line over 80 characters.
- ADR 0052 is 12 words over the kmctl cap, a warning only.
