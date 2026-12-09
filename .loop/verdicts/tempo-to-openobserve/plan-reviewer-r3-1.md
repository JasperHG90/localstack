---
type: verdict
title: 'Verdict: tempo-to-openobserve plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of tempo-to-openobserve: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T14:00:48+00:00'
slug: tempo-to-openobserve
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

The revised design holds. Spike 4 settles R2: on the Enterprise build, a v8 dashboard with the five SQL panels was pushed three times from one file and stayed one dashboard in one folder. The push uses find-by-folder-name, then exact title, then PUT with the current hash. The viewer role can read it and the ingest token is refused. One fact in the plan contradicts its prose (p3). O2 says the dashboard is pushed on every apply, and the prose says git wins. But the trigger is a hash of the folder, so a dashboard lost in a volume wipe or changed in the UI is never restored. This is a quick fix, but O2's live check depends on it, so it needs a second look.

## Checked

- Spike 4's README, stdout and push script. All 44 checks passed. POST mints its own id and allows duplicate titles. `?title=` is a substring match. PUT without a hash gets 500, and with a stale hash 409. Folder names are unique. The viewer can GET and query but gets 403 on writes. The `o2oi_` token gets 401 on dashboard and folder routes. Each panel's SQL returned rows from `stream: default`, `stream_type: traces`.
- The panels' stream matches the cluster. Alloy's otlphttp exporter posts to `/api/default` with no stream-name header (alloy.hcl around line 210), so spans land in the `default` traces stream the spike's SQL reads.
- The cluster runs `openobserve-enterprise` (openobserve.hcl line 123) in local mode, with SQLite metadata on the `openobserve_data` host volume. That matches the spike's limits note.
- Root credentials and the SSH tunnel: `scripts/openobserve_mint_ingest_token.sh` already reads root from `default/openobserve/root` and opens a unix-socket tunnel to `127.0.0.1:5080`. `terraform_data.openobserve_alloy_token` in the applications root `secrets.tf` runs it. The spike pushed straight to the port, but the tunnel pattern is already proven in this root.
- Nothing in `deployments/` refers to Infinity or `grafana/openobserve`, so dropping them leaves nothing to clean up.
- `openobserve-metrics-dashboards` depends on this ticket and reuses the folder and script, so the order is right.
- Problems, Goals and Outcomes against the prose: P1 (producer bypass) and P2 (views, links and alert read only Tempo) each have one cause. O1 to O4 can each ship alone, and `needs: none` holds because the depends_on tickets supply the OpenObserve job and the exporter. O2's touches cover the new folder, the script, services.tf and the test. The prose keeps the Grafana panels until `tempo-removal`, so no outcome touching `openviking.json` is correct. The one mismatch is the trigger in p3.

## Findings

- p1: resolved in round 2. The hand-built Loki line is still O3's check.
- p2: resolved. The revised plan drops Grafana's OpenObserve user and credential, so the credential flow is no longer in the plan.
- p3: open, premise. Intent item 2 says the terraform_data is re-triggered by a hash of the folder. O2's title says the dashboard is pushed "on every apply", and the prose says "the file in git wins". Dashboards live in SQLite on the host volume, so a wipe or a UI edit is invisible to a hash trigger. The repo's own `openobserve_alloy_token` uses `timestamp()` for this exact case. Under a hash trigger, O2's "second apply making no duplicate" check also never runs the script. Make the trigger and O2 agree.

## Notes

- The signed eval rows (r2, r6) still describe the Infinity design: the plugin, the `grafana` user, allowedHosts, and an Infinity path refusal. They need rewriting and re-signing for the dashboard design before the build. That is the eval's job, not a plan risk.
- Every PUT changes the hash even when the body is the same. If the script runs on every apply and should leave an unchanged dashboard alone, it has to compare the stored panels with the file first. Spike 4 shows GET returns them byte-identical, so the comparison can be done.
- The spike's SQL has no `service_name` filter. Operation names like `ov_retrieval.*` and `ov_postgres.*` are specific enough, but the builder may add one.
