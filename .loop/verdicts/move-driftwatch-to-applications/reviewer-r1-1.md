---
type: verdict
title: 'Verdict: move-driftwatch-to-applications reviewer round 1'
description: 'reviewer verdict for round 1 of move-driftwatch-to-applications: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T21:16:17+00:00'
slug: move-driftwatch-to-applications
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The move is clean. Code, tests, build files and README sit in
applications/driftwatch/, both goldsets stay beside the jobspec, and the
justfile, tests and rerank builder all resolve their new relative paths. The
one services.tf edit is an HCL comment inside the templatefile vars object,
not inside any string, so it cannot change the plan. One help string in
build_rerank_goldset.py now says something false; a plain fix.

## Checked

- Diff read as staged vs HEAD (main...HEAD also shows main's own .loop churn,
  which is not this change). Every renamed file is 100% similar except README,
  build_rerank_goldset.py, justfile and tests/test_goldset.py; read each in full.
- services.tf line 775: the edited `#` comment sits in the second argument of
  templatefile(), an HCL object literal, between driftwatch_host and
  driftwatch_image. HCL comments there are not part of any value, so the
  rendered jobspec is unchanged. No heredoc or jobspec file is touched
  (driftwatch.hcl unchanged).
- r1: `uv run --directory applications/driftwatch pytest -q` gives 66 passed.
  The goldset tests call goldset.load / load_rerank / read_text on SHIPPED, so
  a wrong path raises and fails them; they really hit the files that stayed.
  Both goldsets exist under deployments/applications/services/driftwatch/,
  which holds nothing else; src is gone from there.
- r2: `just --justfile applications/driftwatch/justfile show` prints
  `image : ghcr.io/jasperhg90/driftwatch:v0.1.0`. dotenv path
  ../../.devcontainer/.env resolves to the repo root. README has what it is,
  recipes and a new Where it runs table.
- r3: scripts/tf_validate.sh reports Success for deployments/applications.
- r4 (judgment): `git grep services/driftwatch` outside .loop finds only the
  jobspec path, the two goldsets that stayed (services.tf file() calls,
  docs/reference sources, okf table, README), and comments in driftwatch.hcl
  and the Dockerfile naming the goldsets, which did not move. No accepted
  decision record was edited. No reference to a moved file remains.
- build_rerank_goldset.py default --out resolves to the existing
  deployments/.../rerank-goldset.jsonl (checked by evaluating the path).
- Reseed how-to: its only command is the ssh rm of baseline.npz; no cd into
  the old folder. Only its sources front matter changed, correctly.
- Root README layout row already describes applications/ and deployments/.
- I did not run gate_stamp, as the briefing asked. No checklist lines were
  printed for this round.

## Findings

- f1 (docs, non-blocking): build_rerank_goldset.py's --out help still says
  "default: beside this script", but the default is now
  deployments/applications/services/driftwatch/rerank-goldset.jsonl. Make the
  help name that folder.

## Notes

The Dockerfile comment at line 22 names `services/driftwatch/goldset.jsonl
(services.tf)`. That path is relative to services.tf, so it is still true, but
read from applications/driftwatch/ it is easy to misread. Prefixing
`deployments/applications/` would cost nothing (the Dockerfile is not a
jobspec). Optional. The two pytest deprecation warnings (starlette/httpx,
anyio) come from dependencies, not this change.
