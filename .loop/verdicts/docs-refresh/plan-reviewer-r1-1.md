---
type: verdict
title: 'Verdict: docs-refresh plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of docs-refresh: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-28T09:37:35+00:00'
slug: docs-refresh
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Round 1, verdict fail. The plan lists no risks, so there was no spike or acceptance to check. All three findings ask
for a revision. None is a rethink. With p1 to p3 fixed, seven mostly-docs outcomes (only O5 and O6 change behavior)
do not need a split.

## Checked

- The memex job is commented out in deployments/applications/services.tf (~line 865, "Staged, not dead"). The HAProxy
  acl, use_backend and backend at haproxy.hcl:99/113/142 point at 192.168.2.46:8000, which is now embark. The
  MemexLogErrorBurst rule is at alert-rules.yaml:443. The hermes .46-to-8642 rule is at services.tf:76, and the comment
  above it says it was left in only because ufw rules are one-way. Removing the line changes the
  null_resource.firewall["hermes"] triggers, which replaces it and re-runs ufw allow for the two remaining rules.
  That is harmless and matches the plan's expected terraform plan.
- TLS and DNS. acme.hcl asks for the wildcard and the bare domain only (.okf/practices/edge-certificate-names.md), so
  dropping the memex hostname changes no certificate name. bootstrap/ holds no memex DNS record.
- Tests on the route and alert. None read the real haproxy.hcl or alert-rules.yaml for memex. test_haproxy.py and
  test_read_commands.py use the fixture in cli/tests/fixtures/haproxy_cfg.py, test_s3_cutover.py checks other
  backends, and test_breakglass_runbook_facts.py checks only the vault, nomad and consul hostnames.
- The applications justfile recipes init, destroy and state_rm run eval "$(localstack env)" on a line of their own
  under `set shell := ["bash", "-uc"]`, so the claim holds. Every infrastructure justfile recipe is already a shebang
  recipe.
- .devcontainer/.env.example sets the three tokens. Nothing in .devcontainer/ reads them beyond loading .env.
- Home for the C4 page. okf-bundle.md defines .okf/architecture/ as "the design as diagrams", and
  deployment-layers.md sets the shape. cluster-c4.md belongs there.

## Findings

- p1: the O3 deletions break test_how_to_skeleton.py and leave references to the MFA page dangling in four code
  files. The MFA page may also still hold a check that has not been run, plus the only written way to turn MFA back on.
- p2: the outcome facts are missing needs (O2 on O6, O1 and O2 on O7), O7's docs are missing from its touches, and
  O5 and O7 both create the same new test file.
- p3: G3 is broader than O6. Grafana services.json still has memex panels.
