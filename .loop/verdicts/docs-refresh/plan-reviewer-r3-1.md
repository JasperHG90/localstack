---
type: verdict
title: 'Verdict: docs-refresh plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of docs-refresh: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-28T09:41:13+00:00'
slug: docs-refresh
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

Round 3, verdict pass. p4 and p5 are resolved. I found no new risk that
could break the plan, and nothing that needs a spike or a split.

## Checked

- Memex in deployments/infrastructure: haproxy.hcl (99, 113, 142-143),
  alert-rules.yaml (443-473), services.json and cluster-overview.json:207 are
  all in O6. Everything else is comments or the staged identity/OIDC/volume
  entries. In deployments/applications the memex DB role, KV secrets and
  bifrost key stay; they are staging pieces outside O6's edge, alert and
  firewall scope, and G3 does not name them.
- The hermes `.46` rule (deployments/applications/services.tf:76) is still
  there. Nothing else dials hermes 8642 (only hermes.hcl names the port), so
  removing it breaks no caller. Its comment block at 64-67 needs rewording.
- `.env.example` tokens: bootstrap passes VAULT_TOKEN, NOMAD_TOKEN and
  CONSUL_HTTP_TOKEN from Ansible vars, never from .devcontainer/.env, and
  cli/tests/test_s3_cutover.py's check on .env.example asserts only the S3
  lines, so O7 breaks neither.
- O4: docs/README.md:149-151 is the only current link to the PNGs. Other
  mentions are in a decision record and a prototype result file, which stay
  as written.
- The nomad_job list for test_cluster_c4.py: `nomad_job "memex"` is
  commented out at applications/services.tf:874. The test has to skip
  commented resources or it will ask for a memex container that r7 forbids.
  test_memex_staged.py needs the same care to detect that memex is absent.
  This is something to handle while building.

## Findings

- p1: resolved. The MFA page stays and O3 lists every linking site.
- p2: resolved. The needs are in place and each test file has one owner.
- p3: resolved. services.json is in O6, its test and r3.
- p4: resolved. cluster-overview.json is in O6, its test and r3.
- p5: resolved. O4 lists test_cluster_c4.py and drops the mmdc render for the r9 read plus the operator render.

## Notes

O6's checked by says the test asserts `local.firewall_rules` does not "name
memex". The rules hold IPs, not names, so that wording would pass with the
`.46` rule still in place. r3 is exact: its fails_when names `.46` to 8642,
and r3 is what the build runs, so the contract holds. Write the test from r3.
