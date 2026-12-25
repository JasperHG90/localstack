---
type: verdict
title: 'Verdict: hermes-github-app-tokens plan-reviewer round 4'
description: 'plan-reviewer verdict for round 4 of hermes-github-app-tokens: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T13:15:19+00:00'
slug: hermes-github-app-tokens
pass: plan-reviewer
round: 4
body_schema: verdict/1
---

## Summary

Both findings left open in round 3 are fixed. P1 now holds both of the PAT's faults, and only O6 claims it, because O6 is where hermes stops using the PAT and the PAT is revoked. O5's touches now include services.tf. I found no new risk that could break the plan, and the facts match the prose. The ticket does not need splitting.

## Checked

- The round-3 verdict. Each earlier id has a disposition below.
- The Problems, Goals and Outcomes against the prose.
  - P1 (the PAT reaches an org, never expires, and has broad scopes) is fixed by O6 alone.
  - P2 (Vault cannot mint) is credited to O1 to O5. Each of those outcomes builds part of the minting path.
  - P3 is fixed by O7.
  - The `needs` chain O1 to O7 is linear and matches the order the prose gives.
- O6 touches services.tf, where the KV path is set today (services.tf:272). O5 touches it too, for the script variable.
- A grep of `.okf/` and `docs/` for `hermes/github` found only `.okf/components/terraform-roots.md`. Only `.okf/components/hermes.md` mentions the PAT or GH_TOKEN. Both pages are in O7's touches, so O7's grep check can pass.
- The spike citations were checked in rounds 2 and 3 and have not changed since.

## Findings

- p1, p2, p3, p5: resolved in earlier rounds. They stay resolved.
- p4: resolved. P1 holds both of the PAT's faults, and O6, the outcome that retires the PAT, fixes it. O5 now fixes P2.
- p6: resolved. services.tf is in O5's touches.

## Notes

None of these is a finding. The refresher role's policy only needs read on `github/token/hermes`. If the refresher task renders no templates, it does not need `nomad-workloads` attached.
