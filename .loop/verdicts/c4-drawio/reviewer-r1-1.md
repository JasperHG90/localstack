---
type: verdict
title: 'Verdict: c4-drawio reviewer round 1'
description: 'reviewer verdict for round 1 of c4-drawio: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-29T08:13:06+00:00'
slug: c4-drawio
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The five draw.io diagrams replace the Mermaid blocks with the same elements and
relationships. Each render shows no label on a box and no line through a box.
The export script is a faithful port of the upstream script, with only types
and the Linux `--no-sandbox` and `xvfb-run` handling added. The tests assert
each row's `fails_when`, and every gate passes on a fresh stamp. Nothing blocks
the commit.

## Checked

- Gates: `loopctl gate stamp` from the worktree printed `stamp green:
  1af66d5064f526d735e22394a9a809d6d7aeb1df50477dd6b8a44e3a1ca20c6f`, with
  pre_commit, cli_tests and rows r1, r2, r3, r5 and r6 all passing. `kmctl
  check` printed "all checks passed". `pytest -rs` on the two test files gave
  22 passed and nothing skipped, so the `RealCli` test ran against
  `/usr/bin/drawio` with xvfb-run.
- r1: `test_page_embeds_the_five_diagrams_and_no_mermaid` fails on a
  mermaid code fence and requires the linked image names to equal the
  five diagrams. `test_page_images_exist_and_carry_a_diagram` checks that each
  file exists and parses the embedded XML, and `embedded_xml` raises when no
  mxGraphModel/mxfile chunk is present. `-k page` selects both tests.
- r2: `test_edges_...` checks that every cell style lacks `labelWidth` and
  that every edge has a source and a target among the cell ids and a label
  that is not empty once HTML is stripped.
- r3: `-k containers` selects both the job-coverage test and the memex test.
  The regex is anchored at the start of the line, so the commented-out
  `# resource "nomad_job" "memex"` is skipped, and the sanity assert guards
  against an empty parse. I compared the 28 live `nomad_job` resources from
  grep with the inventory vertex ids, and every one is a vertex.
- r5 and r6: I read `scripts/export_drawio.py` line by line against
  `export_drawio_upstream.py`. Only types, the INSTALL text, the docstring and
  `export_command` (`--no-sandbox` on Linux, `xvfb-run -a` when DISPLAY is
  unset) differ. The tests match upstream case for case. They now expect
  `just install_drawio` and set DISPLAY for the fake CLI, which still reads
  `args[-1]` as the source.
- Elements and relationships: I ran `drawio_inventory.py` on all five
  sources, and each reported `problems: none`. I checked them against `git
  show main:.okf/architecture/cluster-c4.md`. Context has 9 of 9
  relationships, AI 8 of 8, observability 10 of 10 and data 17 of 17. Edge
  has 15, because the two HAProxy-to-Vault relationships are merged into one
  labeled "Routes vault.lab to, reads its certificate from [HTTP, Nomad
  template]". Redis is on the AI diagram only, as the briefing states, and
  the page prose now says so.
- r4 (judgment): I viewed each `.drawio.png` at full size and zoomed into the
  tight spots: the OIDC label between Vault and oauth2-proxy (dash), "Copied
  the old store within" and "Pushes logs to". Every label sits on its own
  line or at that line's bend, clear of every box and every other label. No
  line runs through a box. Lines only cross the dashed system boundary, which
  is expected for edges to outside systems.
- Consistency: cluster-c4.md's description, color legend ("Orange"/"Purple"),
  Depicts section and `sources` match the images. The index.md entry repeats
  the new description, and docs/README.md says draw.io. No `Mermaid` text
  about this page remains outside `.loop/`. The summary.md line about C4
  diagrams still holds, and the summary was acked.
- Hook and recipe: the `files` regex covers `.drawio` and `.drawio.png` under
  `.okf/architecture/`. `install_drawio` uses drawio-desktop's
  `drawio-<arch>-<version>.deb` asset name.

## Findings

None.

## Notes

- The Linux branch of `export_command` has no unit test of its own. Only the
  `RealCli` test covers it, and that test is skipped where draw.io is absent.
  A small test asserting the built argv on Linux, with and without DISPLAY,
  would be cheap if this script grows.
- The ov-sync-consumer to OpenViking label was shortened from "Writes and
  deletes resources in" to "Applies changes to". That is fine, though less
  specific.
