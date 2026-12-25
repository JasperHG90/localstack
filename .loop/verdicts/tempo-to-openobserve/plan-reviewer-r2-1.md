---
type: verdict
title: 'Verdict: tempo-to-openobserve plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of tempo-to-openobserve: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-08T13:06:20+00:00'
slug: tempo-to-openobserve
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round 1 findings are fixed, and I found no new risk that could break the plan. p1 is closed by the hand-built Loki log line in intent item 4, O3 and r6. p2 is closed by the credential flow in intent item 3. The infrastructure root writes `default/grafana/openobserve`, which Grafana's policy can read, and the applications root, which applies second, creates the non-root user. The one claim p2's fix relied on that no spike had tested was the allowedHosts path prefix. I checked it against Infinity 3.7.1's source, and it holds.

## Checked

- Round 1 verdict, revised plan, facts.json and re-signed eval rows r1 to r6.
- p1: intent item 4 states the link is armed but not live. O3's checked-by and r6 both use a hand-built log line pushed to Loki that carries a real OpenObserve trace_id. That check can run today.
- p2: the existing grafana secrets use `default/grafana/admin` and `default/grafana/oidc` in `deployments/infrastructure/secrets.tf`, and services.tf passes them to the jobspec by path. The new `default/grafana/openobserve` follows the same pattern and stays inside the grafana policy. The infrastructure root applies first, so the grafana job's Vault template has its secret on a fresh build. The applications root reads the fixed path and creates the user. O2 touches now include both services.tf files and infrastructure secrets.tf. r2 refuses a root login, a literal password and a bare-host allowedHosts.
- The allowedHosts path prefix (not spiked): in Infinity v3.7.1, `CanAllowURL` in `pkg/infinity/client.go` requires both `strings.HasPrefix(urlString, allowedUrl)` and a hostname match. So `http://<oo>:5080/api/default/_search` admits `_search?type=traces` and refuses `/api/default/users`. r6's live check that a non-search path is refused matches this.
- Spike 3 again: the datasource has no base URL, uses basicAuth and needs allowedHosts. This matches the provisioning the plan describes.
- Problems, Goals and Outcomes against the prose: P1 is the producer bypass and P2 is Grafana reading only Tempo, one cause each. O1 to O4 each ship alone. `needs: none` holds because OpenObserve and Alloy's exporter come from the depends_on tickets. The touches cover what the prose says changes.

## Findings

- p1: resolved. The log-to-trace check uses a hand-built Loki line.
- p2: resolved. The credential path, the root ordering, the non-root user and the path-limited allowedHosts are all in the plan, its touches and its eval.

## Notes

- The plan does not say how the applications root calls OpenObserve's users API. That root has no OpenObserve provider, only `null`, so it is probably a `null_resource` with a curl call. The build should make it idempotent: on re-apply the user already exists, and a changed password needs an update, not a create. This is a build detail, not a plan risk.
- In `CanAllowURL` the prefix test runs on the raw URL string, so a path such as `/api/default/_search/../users` passes it. Whether OpenObserve resolves the `..` is worth one curl during the r6 check. If it does, the protection rests only on the user's role.
- A path-prefix allowedHosts may make the Infinity health check fail, because the check calls a URL outside the prefix. That is cosmetic: queries and alerts still run.
- The round 1 note still applies. Spike 3 sent only an ungrouped count through Infinity. The grouped panels may need a partition-by-values transformation.
