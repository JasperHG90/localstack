---
type: verdict
title: 'Verdict: no-inline-config-docs reviewer round 2'
description: 'reviewer verdict for round 2 of no-inline-config-docs: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T12:12:59+00:00'
slug: no-inline-config-docs
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

The three findings sent back are fixed in this tree, and the stamp is green. Main has moved again since the rebase, though. tempo-removal and openobserve-model-provider have landed, and merging this branch would bring back the Tempo scrape job that main deleted and collide with main's ADR 0054. That is f4, and it blocks.

## Checked

- `gate_stamp no-inline-config-docs` came back green, fingerprint 0e6b2d19…6c59. pre_commit and cli_tests passed. r1 passed 47 tests, r2 16, r3 26, r4 340 and r5 1720.
- f1: test_grafana_openobserve_links.py is gone from the worktree. The re-signed r4 command no longer names it, and every file r4 does name exists on current main. The worktree's base d664d01b5 contains grafana-loki-removal.
- f2: nats.md:56 and observability-pipeline.md now cite prometheus/prometheus.yml. The `sources` front matter of observability-pipeline, openobserve, nats, hermes, monitoring.md, python-observability.md and the how-to gained prometheus.yml, otel-hostmetrics/config.yaml, bifrost/config.json and hermes/config.yaml, as the staged diff shows.
- f3: BEING_REMOVED now maps loki.hcl to loki-removal and has no grafana line.
- Drift: `git log d664d01b5..main` shows tempo-removal (2d6c71c92) and openobserve-model-provider (9e8b64011) landed after the base. `git diff d664d01b5 main -- prometheus.hcl` removes `job_name: tempo`. The worktree's prometheus.yml still has that job. Main's .okf/decisions holds 0054-remove-tempo-without-a-soak…. I also ran the detector on current main's deployments tree: it finds only the sites this ticket moves (tempo.hcl is gone), so main added no new inline document.

## Findings

- f1: resolved. r4 was re-signed without the deleted file, and the branch was rebased past grafana-loki-removal.
- f2: resolved. Both pages now cite the right file, and the `sources` lists name the moved files.
- f3: resolved. loki.hcl now maps to loki-removal.
- f4 (blocking, bug): rebase onto current main again. Delete the `tempo` scrape job from services/prometheus/prometheus.yml, as main did in the inline copy. Renumber ADR 0054 with kmctl check fix and base, and update the test docstring and the error message that cite it. Drop the tempo.hcl line from BEING_REMOVED. Fix observability-pipeline.md's mention of a tempo target. Then re-stamp, and re-run the equivalence check for prometheus against main's version, which has no tempo job.

## Notes

r6 and r7 are still to be judged at apply.
