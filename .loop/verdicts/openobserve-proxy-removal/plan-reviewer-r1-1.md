---
type: verdict
title: 'Verdict: openobserve-proxy-removal plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-proxy-removal: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T09:55:15+00:00'
slug: openobserve-proxy-removal
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. R1 is settled by spike:openobserve-proxy-removal/1. The operator confirmed the browser sign-in through Dex on 2026-12-12, which ADR 0057 makes the gate. Point 7 keeps native root login, as ADR 0057's MUST requires. The code the plan names exists and matches what the plan says. One gap remains: O2's page list and its check miss two pages that call the proxy current without naming it.

## Checked

- Spike 1: README outcome, stdout, run.json (exit 0). From firebat with the edge's Host header, 5080 answers `/` with a relative 308 to `/web/`, `/web/` serves OpenObserve's page, and `/config/dex_login` leads through Dex to Vault's `lab` authorize page with the `openobserve.lab` redirect. That answers R1. The code exchange at `/config/redirect` was not run, but the proxy forwarded it unchanged during the operator's sign-in, so the spike's reasoning holds.
- ADR 0057 lines 59-65: native login is a MUST, and the proxy stays only until the operator confirms. That matches points 7 and 9.
- The infrastructure root: `backend openobserve` at haproxy.hcl:211-214 (4183, plus a comment that becomes stale), `oauth2_proxy_openobserve` firewall entry services.tf:462, `nomad_job.oauth2_proxy_openobserve` services.tf:814, `local.openobserve_redirect_url` and its `redirect_uris` line oidc.tf:513/545, the two KV writes secrets.tf:328/345 with `delete_all_versions = false`. The shared cookie secret and client stay in use by the other two proxies. Everything the plan lists is there.
- The applications root's `openobserve` firewall entry already admits 192.168.2.30 to 5080 (applications/services.tf:71).
- I grepped the whole repo (excluding .loop) for `oauth2-proxy-openobserve`, `oauth2_proxy_openobserve`, 4183 and `openobserve_redirect_url`. Every code and test hit is in the plan: tiles.json:142, test_tiles.py:267, test_haproxy.py:17/137/164, test_dex.py:9, check_oauth2_proxy_guard.py:25, openobserve.hcl:8. The test_dex `openobserve_redirect_url` hits belong to Dex's own template variable in the applications root, which is not the infrastructure local, so they stay. No pre-commit hook or test globs the proxy jobspec by pattern.
- Docs and knowledge pages naming OpenObserve and a proxy: every hit is listed except the two in p1. The `.okf/*/index.md` files regenerate through `kmctl check --fix`.
- The 2.0 facts: one problem, one goal, one behaviour outcome that ships alone, and one support outcome that needs it. The touches match the prose apart from p1.

## Findings

- p1: `.okf/components/terraform-roots.md` and `docs/reference/vault-human-auth.md` still describe three oauth2-proxy instances, or an openobserve copy of the client secret. The plan does not list either page, and O2's grep for the job name or 4183 would pass with both still wrong. terraform-roots.md also lists cross-root couplings. The edge now names OpenObserve's port 5080 directly, a port that belongs to an applications-root job, so that page needs the new coupling too. Fix it by adding both pages to point 8 and O2's touches, and by widening O2's check beyond the literal job name.

## Notes

- One infrastructure apply re-registers HAProxy and destroys the proxy. The UI may drop for a few seconds, and nothing in the plan breaks from it.
- The guard script's docstring also says OpenObserve sits behind its own oauth2-proxy. That falls under point 5's edit of the script.
