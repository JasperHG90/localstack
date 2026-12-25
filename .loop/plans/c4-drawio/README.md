---
type: plan
title: 'Plan: c4-drawio'
description: Replace the five Mermaid C4 diagrams in cluster-c4.md with draw.io diagrams whose edges route around boxes, rendered and checked by eye.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T07:47:26+00:00'
slug: c4-drawio
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# c4-drawio

Relayed from: docs-refresh, O4: the operator rendered the Mermaid C4 diagrams on GitHub and found edge labels and lines on top of boxes

## Intent

docs-refresh landed five Mermaid C4 diagrams in
`.okf/architecture/cluster-c4.md`. Rendered with mermaid-cli 12.2.0 on
2026-11-29, they draw every relationship as a straight line from box to box
with its label at the midpoint, so lines and labels cross boxes. Reordering
and shorter labels did not fix it: the renderer has no edge routing. The
operator asked for the draw.io approach, which is the drawio-architecture
skill in github.com/JasperHG90/skills: C4 notation in draw.io, orthogonal
edges routed around boxes, one house style, and a render looked at before a
change counts as done.

The five diagrams (System Context, and Container views for edge and
identity, data and the ov-sync path, AI services, observability) become
five `.drawio.png` files in `new:.okf/architecture/cluster-c4/`, exported by
draw.io desktop with the diagram source embedded, so anyone can open and
edit them in draw.io and GitHub shows them as images. They show the same
elements and relationships as the Mermaid blocks, in the skill's style
(orange owned, purple external, dashed boundary). `cluster-c4.md` keeps its
prose and Depicts section and embeds the five images in place of the
Mermaid blocks. Its front matter `description` and the link text at
`docs/README.md:149` both say "in Mermaid" and change to say draw.io. Every Nomad job's box has the job's resource name as its
cell id, so `cli/tests/test_cluster_c4.py` can keep checking that every
`nomad_job` in both roots has a box, now by reading the XML embedded in the
PNGs.

The operator pointed at initech-internal/knowledge-management for how a repo
keeps such diagrams: each `.drawio.png` sits beside its `.drawio` source,
and a prek hook, `drawio-export` (`scripts/export_drawio.py`), compares the
XML each PNG embeds with its source and re-exports a missing or stale PNG
with the draw.io CLI, failing the commit so the new PNG is staged. A current
PNG needs no draw.io, so `just pre_commit` passes without it. This ticket
ports that script and its tests (as `new:cli/tests/test_export_drawio.py`,
since the gate runs only `cli/tests`), adds the hook to
`.pre-commit-config.yaml` for `.okf/architecture/`, commits the five
`.drawio` sources, and adds a `just install_drawio` recipe. The port adds
what Linux needs: `xvfb-run` when there is no display, and `--no-sandbox`.

Trebuchet MS, the style's font, is not installed in the devcontainer, so the
font strings name Liberation Sans as the fallback and the exported PNG uses
it.

How anyone can tell it worked: the skill's inventory script reports
`problems: none` for each file, the renders show no label on a box and no
line through a box, and the test passes.

## Problems

- P1: the Mermaid C4 diagrams in `cluster-c4.md` draw lines and labels across boxes, and Mermaid's C4 renderer cannot route edges around them

## Goals

- G1: the architecture diagrams are readable and editable from the repository

## Outcomes

### O1: five draw.io C4 diagrams replace the Mermaid blocks, each with no line or label across a box
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `.okf/architecture/cluster-c4.md`, `docs/README.md`, `new:.okf/architecture/cluster-c4/context.drawio`, `new:.okf/architecture/cluster-c4/edge.drawio`, `new:.okf/architecture/cluster-c4/data.drawio`, `new:.okf/architecture/cluster-c4/ai.drawio`, `new:.okf/architecture/cluster-c4/observability.drawio`, `new:scripts/export_drawio.py`, `new:cli/tests/test_export_drawio.py`, `.pre-commit-config.yaml`, `justfile`, `new:.okf/architecture/cluster-c4/context.drawio.png`, `new:.okf/architecture/cluster-c4/edge.drawio.png`, `new:.okf/architecture/cluster-c4/data.drawio.png`, `new:.okf/architecture/cluster-c4/ai.drawio.png`, `new:.okf/architecture/cluster-c4/observability.drawio.png`, `cli/tests/test_cluster_c4.py`
- checked by: `cli/tests/test_cluster_c4.py` reads the embedded XML and asserts each page image exists and carries a diagram, every edge has a source, a target and a label, no cell sets `labelWidth`, every `nomad_job` in both roots is a cell id on a container diagram, and memex is not; `cli/tests/test_export_drawio.py` covers the export hook; `python3 scripts/export_drawio.py --check` passes on the five sources; the skill's `drawio_inventory.py` reports `problems: none`; a reviewer looks at each render
- seen by: operator

## Could invalidate this plan

- none
