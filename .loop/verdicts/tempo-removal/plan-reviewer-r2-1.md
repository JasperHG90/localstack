---
type: verdict
title: 'Verdict: tempo-removal plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of tempo-removal: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:11:40+00:00'
slug: tempo-removal
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both findings from round 1 are fixed. The plan now applies only from main after landing, from saved plans, and stops on any create or any change outside the listed jobs. That covers the risk that this ticket's own applies re-create Grafana or clash with grafana-loki-removal. O2's touches now match the files that name Tempo. No open risk could break the plan.

## Checked

- The new "Applying beside grafana-loki-removal" paragraph. It applies from main after ticket_land, from saved plans (`.claude/skills/onboard-repo/SKILL.md` section 4 exists and uses `-out`), refuses any create or any change outside a named list of jobs, accepts "dead or absent" for the job, and falls back to `nomad system gc` for tempo_data.
- Eval r7 now says dead or absent, and r4 is unchanged.
- O2's touches against a fresh `grep -rliw tempo` over deployments, scripts, cli, applications, docs, .okf and README.md. Every hit is listed, with three exceptions. Two are history or files grafana-loki-removal deletes: the spike citation in `scripts/openobserve_push_dashboards.sh`, and `test_grafana_openobserve_links.py`. The third is `cli/tests/test_openobserve_alerts.py`, covered in Notes.
- The jobs the saved plans may update match the jobspecs whose comments the plan edits: loki, ov-sync-consumer, embark, backup-s3, alloy, prometheus and dash.

## Findings

- p1: resolved. This ticket applies only from main after landing, from saved plans, and stops on any unexpected create, destroy or change.
- p2: resolved. O2's touches now list every file that names Tempo outside history, plus the new `test_tempo_removed.py`. The keyless how-tos are to be rewritten, not just stripped of the word.

## Notes

- `cli/tests/test_openobserve_alerts.py` survives grafana-loki-removal. Its worktree copy still holds the `TEMPO` set (line 32), and it is not among the files grafana-loki-removal deletes. So r4 as worded does not exempt it, though the dispatcher's message says it does. Either the builder edits it, or r4 and the prose name it as an exemption. Either way it is a small fix found at build time and does not break the plan.
- The reverse direction is outside this plan. If tempo-removal lands and applies first, grafana-loki-removal applying from a branch that is not rebased would re-create Tempo. grafana-loki-removal's plan has no matching rule. The dispatcher should tell that builder to rebase and check its saved plans for creates before applying.
