---
type: verdict
title: 'Verdict: c4-drawio plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of c4-drawio: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-29T07:50:02+00:00'
slug: c4-drawio
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works. One premise finding: O1's touches miss docs/README.md, and
both that link and the page's description still say "in Mermaid" (p1).

## Checked

- Embedding and reading back: I rendered the skill's template with
  `render.py --embed` (draw.io desktop 32.7.4 under xvfb) and read the PNG
  with `drawio_inventory.py`. The source comes back with every cell id intact,
  so the test can find `nomad_job` resource names as cell ids by decoding the
  PNG with the standard library.
- Cell id = job name: the current Mermaid aliases already use the `nomad_job`
  resource names. openviking, redis and seaweedfs each show up on two
  diagrams, but never twice on one, so ids stay unique within each file. memex
  is commented out, and the existing `^resource` parser already skips it.
- The font: Liberation Sans is installed. Trebuchet MS is not, as the plan
  says.
- labelWidth and edge labels: the skill's style.md bans `labelWidth`, and none
  of its style strings set it. Every Mermaid Rel has a label.
- Pre-commit: no hook touches PNGs, and `.okf/` already holds files that are
  not markdown (prototypes/).
- Problems, Goals and Outcomes match the prose. There is one behaviour
  outcome, it fixes P1, and it waits on nothing. Its touches leave out
  docs/README.md (p1).

## Findings

- p1 (premise, blocking): docs/README.md:149-150 and cluster-c4.md's
  front-matter description call the diagrams Mermaid. The plan keeps the
  page's prose and does not list docs/README.md in O1's touches.

## Notes

No risks are listed and no spikes are cited. Edges routing around boxes
depends on hand-placed waypoints, which draw.io does not do for you. The
judgment row r4 and the skill's render-and-look loop cover that, so it is a
build risk, not a plan risk.
