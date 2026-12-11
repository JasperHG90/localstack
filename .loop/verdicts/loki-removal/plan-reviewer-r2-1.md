---
type: verdict
title: 'Verdict: loki-removal plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of loki-removal: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T18:10:34+00:00'
slug: loki-removal
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

No open risk could break the plan. Both round 1 findings are resolved. O2's touches now cover every tracked file that names Loki as running. The plan's Removal section and eval row r3 now count older ticket names, the retired MinIO page and past-tense lines as history. R1 and R2 stay settled by spikes 5 and 2. Problems, Goals and Outcomes still match the prose.

## Checked

- p1: ran `git grep -il loki` outside `.loop/`, then compared the hits with O2's touches. Every page that names Loki as running is now listed. The files left over are history or out of scope. They are: decision records, `.okf/log.md`, `minio.md`, `assets/`, the TUI snapshots, `test_grafana_removed.py`, and `test_openobserve_alerts.py` and `test_openobserve_dashboards.py`, which cite the ticket `grafana-loki-removal` and the frozen Grafana parity record. Some hits only name Alloy components: `nomad_alloc_targets.py` and its test name `loki.enrich`. The rest are generated indexes (`docs/*/README.md`, `.okf/*/index.md` except decisions) that `kmctl check --fix` rebuilds from the descriptions of pages already in touches. `.claude/rules/` is outside the scanned set.
- p2: r3's history now names decision records, `.okf/log.md`, `minio.md`, loop ticket and spike names containing loki (N1-, R10-, R13-), fixtures, snapshots, the parity record and past-tense lines. It allows by name the two comments kept on purpose: `embark/config.toml:19` and the `rules_hcl` heredoc at `machine_roles.tf:113`. Both exist as the plan says.
- The Applying section now says openobserve-dex-signin is on main and keeps targeted saved plans for order, with a full plan at the end that is not applied. Step 6 also removes any port-9095 rule, and r6 matches.
- Problems, Goals and Outcomes. There is one problem and one goal. O2 is the only behaviour. O1, a read-only check, and O3, a draft record, are support outcomes and cannot ship alone. The `needs` and `fixes` are right.

## Findings

- p1: resolved. The missing nodes, components and practices pages are now in O2's touches.
- p2: resolved. r3 and the Removal section now count the older history.

## Notes

`embark.hcl` and `registry.hcl` are jobspecs in the applications root. If their comment edits show as a `nomad_job` diff, no step targets them, because step 5's "any job whose comment edit shows" covers only the infrastructure root. The final full plan would list them, and the plan already requires every listed change to be accounted for. So this cannot break the plan, but the builder should expect it and record it.
