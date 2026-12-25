---
type: verdict
title: 'Verdict: openobserve-databases-view plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-databases-view: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-10T09:04:27+00:00'
slug: openobserve-databases-view
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spike 1 shows that installing into the venv with `pip --python` plus `PYTHONPATH` set to the auto_instrumentation folder gives CLIENT spans with the attributes OpenObserve v1.2.0 stamps. It also shows the live tail and the rollup both fill `/databases` and `/queries`. One risk is not settled as the plan claims: R3, memory. Its evidence leaves out log dashboards running at the same time, and that combined case is the one that matters at 1536 MiB.

## Checked

- R1 and R2 against spike 1's README, stdout and run.json (exit 0). 12 of 12 statements gave CLIENT spans with db.system, db.name, db.statement (placeholders only) and net.peer.name. That held for pools opened before and after init_tracer and for a bare connect. The `--target` failure is shown both ways. OpenObserve returned rows from the live tail and again after the 900 s rollup. `/instances` came back empty, which the plan states as a known gap.
- The base image env (docker inspect v0.5.6-2) sets no PYTHONPATH, so setting it in the task env replaces nothing.
- `ov.conf.json`'s traces block (grpc to 127.0.0.1:4319, service_name openviking, no sampler). The jobspec command (`/app/.venv/bin/python -m ov_ext ... --with-bot`). `openviking_image` at services.tf:613. The Dockerfile's existing `--target` steps, where the plan explains why the new step differs.
- R3 against spike 2 (exit 0: peak 439 MiB anon, about 250 above idle, some of it the backfill), spike:openobserve-logs/9 (two 24 h tabs at 1237 MiB under 1536m, a 1380 MiB bar, and 1 h peaks with no plateau) and spike:openobserve-log-dashboards/4 (anon does not come back down).
- The 2.0 facts. One behaviour outcome, O1, fixes the one problem, P1. Its touches cover the Dockerfile, services.tf, the jobspec, the new test and the two okf pages the prose names. needs: none matches the prose. Its depends_on openobserve-logs is a ticket dependency, and that plan's O3 sets 1536 MB.

## Findings

- p1: R3's settlement does not cover log dashboards and Databases spans together under 1536m. The two loads add up to about 1390 to 1490 MiB anon. The spans-per-day figure is a floor counted from transactions, not statements. Either a combined spike or an operator acceptance is needed before R3 counts as settled.

## Notes

The real ov_ext server with `--with-bot` and any async pool in ov-ext's delta store were not exercised. The after-apply check in O1 covers that, and a miss would show up as an empty page, not damage, so I did not raise it as a finding.
