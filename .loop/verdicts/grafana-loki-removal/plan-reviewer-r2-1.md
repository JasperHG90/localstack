---
type: verdict
title: 'Verdict: grafana-loki-removal plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of grafana-loki-removal: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T10:34:08+00:00'
slug: grafana-loki-removal
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round-1 findings are resolved, and I found no new risk that could break the plan. The frontend footnote is now in scope, with a build path that works. The touches now match the prose: the broken tests, the tfvars example, the frozen parity fixture and the docs/.okf sweep are all listed.

## Checked

- The `dash_frontend_version` and `dash_backend_version` tags are both "0.3.0" at deployments/applications/services.tf:926-927. In applications/dash/justfile, `rebuild-frontend` reads its tag from that same line in services.tf. So bumping the tag to 0.3.1 and then running `just rebuild-frontend` builds and pushes exactly the image the job will pin. docs/how-to/rebuild-the-dash-images.md exists, and the plan pushes the image before the applications apply.
- O1 to O4 touches against the prose. Every file the prose says changes now appears in an outcome's touches.
- Nothing else changed in the approach. The twin count, the token's readers, the firewall, edge, OIDC and variable facts all still hold, as round 1 checked.

## Findings

- p1 (resolved): index.html is now in scope with the 0.3.0 to 0.3.1 frontend bump and the push before the applications apply. The final grep now covers applications/, and O3 touches index.html and services.tf, with a check over both the frontend and the tag.
- p2 (resolved): O1 lists the new frozen fixture and the three parity tests. It no longer lists the two OpenObserve files whose change the prose never described. O2 lists test_openobserve_watcher.py, test_no_minio.py, prod.tfvars.example, identity.tf (which has Grafana comments), embark.hcl, tempo.hcl and the new removal test. O4 uses globs over docs/ and .okf/, names the two sign-in how-tos it deletes, and states that accepted decision records and log.md stay.

## Notes

Two small points for the builder, neither worth another round:
- The prose names loki.hcl comments, but loki.hcl names Grafana only in the image path `docker.io/grafana/loki`. There is no comment to fix there, so leaving loki.hcl out of O2's touches is consistent.
- deployments/applications/services/openviking.hcl:172-177 has comments that say Grafana panels and grafana/alert-rules.yaml are live. The final grep will find them, and they describe current state, not history. Editing a jobspec comment re-registers OpenViking. The builder should choose one of two things: edit the comment while some other change already touches that file, or record in the report that the stale comment is knowingly left in place, as the terraform-file-layout rule allows for jobspec text.
