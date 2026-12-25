---
type: verdict
title: 'Verdict: cluster-maintainer-sandbox reviewer round 2'
description: 'reviewer verdict for round 2 of cluster-maintainer-sandbox: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-25T20:16:22+00:00'
slug: cluster-maintainer-sandbox
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 is fixed and nothing else in the module changed. The ticket can be committed.

## Checked

- **Gates.** I ran `gate_stamp` on this tree: green, fingerprint f8b23f02, both gates and rows r1 to r5 and r7, none cached.
- **What changed.** I compared the module with my round 1 copy. Only the README differs, by the new paragraph, so my round 1 checks of the code, r6 included, still hold.
- **Wording.** I read the README's Sandbox section and ADR 0070 in full. The new text matches what I measured in round 1, and the shortened sentences in the ADR keep their meaning.

## Findings

**f1**: resolved. The README says the sandbox does not limit Unix sockets, to mount none, and to check what the scheduler mounts. ADR 0070 makes it a MUST NOT and no longer says "only way out". The deploy plan stub asks for the check of Nomad's Task API socket and of multipath TCP.
