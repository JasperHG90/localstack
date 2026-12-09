---
type: verdict
title: 'Verdict: tempo-to-openobserve reviewer round 2'
description: 'reviewer verdict for round 2 of tempo-to-openobserve: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T14:45:26+00:00'
slug: tempo-to-openobserve
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All three findings from round 1 are fixed. The derived-field URLs now reach Grafana as `$${...}`, which Grafana's provisioning turns into the literal `${...}` it needs. The r3 test now models the Nomad pass and would fail on the old three-dollar URLs. The how-to no longer sends bridge-networked tasks straight to Tempo. Nothing in the touched paths regressed.

## Checked

- Gates: I ran `gate_stamp tempo-to-openobserve`. It was green at fingerprint d8fbc9b6…: pre_commit and cli_tests passed, r1 passed 10 tests, r2 24, r3 3, r4 5, and r5 1018 (pre_commit, the full CLI suite and kmctl check).
- f1, run for real. In /tmp/rv2 I copied the two `url:` lines from the worktree's `grafana.hcl` into a jobspec heredoc, rendered it with Terraform `templatefile`, and parsed the result with `nomad job run -output`. templatefile gave `trace_id=$$${__value.raw}`. The `EmbeddedTmpl` Nomad would submit holds `trace_id=$${__value.raw}`, `from=$${__from}000` and `to=$${__to}000` on both lines. Grafana's interpolateValue turns `$$` into `$`, so the link template keeps `${__value.raw}` for Grafana to fill in when someone clicks it. consul-template only acts on `{{ }}`, so it leaves the URL alone.
- f2: `_nomad_jobspec` sits between `_templatefile` and `_grafana_provisioning` in the `loki` fixture. Running the same three helpers in Python, three dollars gives `''` and four gives `${__value.raw}`. `test_derived_fields_open_the_trace_in_openobserve` asserts `query["trace_id"] == "${__value.raw}"` and the same for from and to, so it fails on the round 1 tree. The module docstring describes the three passes correctly.
- Consistency: the comment above `derivedFields` and the paragraph in `.okf/components/observability-pipeline.md` both now say four dollars over three passes, and that matches what I measured. No "three dollars" claim is left in the tree. The statement that the old Tempo links "had two, so they arrived empty" also holds: Nomad leaves the unknown `${__value.raw}` for runtime, and Grafana then empties it.
- f3: step 2 of the how-to now tells bridge-networked tasks to use host networking and warns that exporting straight to Tempo leaves OpenObserve without the spans. The closing paragraph now names OpenObserve as the place the link opens. The page still follows the how-to skeleton, and the pre_commit gate checks that.

## Findings

- f1 (resolved): the four-dollar URLs at `grafana.hcl` lines 163 and 171 render correctly through templatefile and Nomad. I checked this with real binaries.
- f2 (resolved): the test models all three passes and fails on the old URLs.
- f3 (resolved): the how-to points bridge tasks to host networking instead of straight to Tempo.

## Notes

The new line 144 in `observability-pipeline.md` is 108 characters long. The file already has many lines longer than 80, and no gate checks line length, so I raised no finding.
