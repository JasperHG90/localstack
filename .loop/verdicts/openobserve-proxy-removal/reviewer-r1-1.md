---
type: verdict
title: 'Verdict: openobserve-proxy-removal reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-proxy-removal: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T10:14:35+00:00'
slug: openobserve-proxy-removal
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The Terraform and code change is complete and correct. The HAProxy backend now points at 192.168.2.29:5080. The proxy's nomad_job, jobspec, two KV writes, firewall entry, redirect local and redirect URI are all gone. Nothing in either root still refers to a removed resource or local, and the shared client and cookie secret stay for dash and registry-ui. All gates and rows r1 to r5 are green on my own stamp. Three knowledge pages still describe the proxy as current. Each is a plain docs fix, so the verdict is fix.

## Checked

- My gate_stamp openobserve-proxy-removal came back green (fingerprint b86eaaf2...). pre_commit and cli_tests passed. r1 passed 2 tests, r2 passed 1, r3 passed 29, r4 exited 0, and r5 exited 0 with 1793 tests, the greps and kmctl check.
- I read the full staged diff, including the deleted jobspec and the drawio. I looked at the re-rendered PNG: the proxy box is gone and the HAProxy edge goes straight to OpenObserve.
- Terraform: I grepped deployments/ for oauth2_proxy_openobserve, oauth2-proxy-openobserve, 4183 and openobserve_redirect_url. The only hits are the applications root's Dex `openobserve_redirect_url` template var (local.openobserve_dex_redirect_url), which has nothing to do with this change. No comment about a third proxy is left in services.tf, secrets.tf or oidc.tf. The jobspec comment edit in openobserve.hcl matches plan point 6.
- Eval rows. r1's test reads the static http port from openobserve.hcl, then asserts it is 5080, that it equals the backend port, the orangepi4a constraint and host .29. r2's test asserts the jobspec file is absent. It also asserts that no .tf in either root names the proxy or 4183, that the callback URL is gone, and that the client keeps both locals without naming openobserve. r3 asserts a one-job list and the SSO/Dex auth text. r4 runs the script with only the two live jobspecs listed. All four rows would fail if the behavior broke.
- r6 (judgment): pending apply. The live curl, nomad, ufw and vault checks, the manual ufw delete and the KV metadata delete can only run from main after landing. That is not a failure.
- Leftover references: I grepped the whole tree outside .loop/ and decisions/. The remaining mentions of oauth2-proxy-openobserve in dex.md, openobserve.md and orangepi4a.md are dated history. The leftovers that still describe the proxy as current are f1, f2 and f3.
- Extra changes outside the plan: the bifrost test and bifrost.md now use IP .14, which matches the operator's config change. Adding dex to placement.md, fixing the client count in vault-login-mfa.md and changing deployment-layers.md to "two oauth2-proxy jobs" are all correct. The guard script's docstring ("no pre-commit hook or test runs it") agrees with edge-proxy.md and docs/reference/registry-ui.md.
- The how-to keeps its skeleton: steps renumber 1 to 3 with no gaps, and the CLI suite includes test_how_to_skeleton.

## Findings

- f1: in .okf/components/edge-proxy.md, lines 38-39 read "Three of those backends are oauth2-proxy jobs ... dash, registry-ui and OpenObserve", and line 118 lists "openobserve" under "An oauth2-proxy gate". The plan names this page, and the builder updated its other sections, but missed these two. The r5 grep does not catch them.
- f2: the .okf/nodes/orangepi4a.md front matter description, and the generated .okf/nodes/index.md line, still say the node runs OpenObserve's oauth2-proxy.
- f3: .okf/components/dex.md line 104 still lists the browser sign-in as owed by the operator. The plan's intent records that the operator confirmed it on 2026-12-12.

## Notes

The edge now forwards every /api/ path on 5080, so root's Basic auth is reachable without a Vault sign-in. openobserve.md's Sign-in section records this and weighs the trade-off, as plan point 7 asks.
