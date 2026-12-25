---
type: verdict
title: 'Verdict: alloy-durable-positions plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of alloy-durable-positions: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-10T07:41:50+00:00'
slug: alloy-durable-positions
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The plan still holds. The only change since round 1 is R3's text. It now cites spike 3, which measured what one more replay costs: about 2 of 181 minutes of lines lost in Loki from the steady host streams. The ticket records an operator acceptance of the revised risk (2026-12-10T07:40:43, reason "one last replay into Loki, ~2 min of Loki lines lost, as on 2026-12-09"). Nothing else in the plan changed, and I found no new risk that would break it.

## Checked

- Spike 3 README, stdout.txt and run.json. Five steady series (journal on jetson-orin-nano and orangepi4a, nomad on firebat, orangepi4a and ubuntu) each have lines in 179 of 181 minutes. radxa's replay-heavy stream has 181 of 181, and jetson's nomad stream is too sparse to judge. Exit 1 is the script reporting gaps, not a crash. stderr is empty. The R3 text ("the same 2 of 181 minutes from five of the six steady host streams") matches the output.
- The acceptance: `.loop/tickets/alloy-durable-positions.json` `accepted_risks` holds a second entry, recorded after the R3 text was revised, whose reason names the 2-minute loss. So the cost was accepted knowingly, not just the round-1 wording.
- R3's guard: `.loop/plans/openobserve-logs/README.md` has `depends_on: [alloy-durable-positions]`, so the OpenObserve leg, where a replay would drop lines older than 5 hours, cannot ship first.
- Round 1's checks of R1 (spike 1) and R2 (spike 2), the `services.tf` and `alloy.hcl` claims, and the 2.0 facts (P1, G1, O1 support needed by O2 behaviour, touches) still apply. The Intent, Problems, Goals and Outcomes sections are unchanged.

## Findings

None.

## Notes

- The Intent still says Loki "absorbed" every replay "at the cost of the OOM restarts". Spike 3 shows those restarts also lost about 2 minutes of lines. That is a wording lag that R3 now states correctly, and it is not a finding.
- R3 still says it "stays open here until they record that with `loopctl plan accept`". The acceptance has now been recorded, so that sentence is stale but harmless.
- The build-time note from round 1 still applies. For the post-apply check, use `nomad job restart -reschedule alloy` or a real field change, not a comment-only edit, so that a new allocation actually starts on the volume.
