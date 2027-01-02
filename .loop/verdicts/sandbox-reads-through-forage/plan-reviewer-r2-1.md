---
type: verdict
title: 'Verdict: sandbox-reads-through-forage plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of sandbox-reads-through-forage: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T18:16:25+00:00'
slug: sandbox-reads-through-forage
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both findings of round 1 are resolved, and I found no new risk that would break the plan. The pass rests on the operator accepting the shared cookies in record 0095, as the plan says.

## Checked

- The revised plan against my round 1 verdict, its outcomes and `touches` included.
- Spike 3: its output, exit and scripts. The `sed` line ran on a copy of the running image's own settings, and forage's loader then read `cache.enabled` as false. The cookie set in one browser read came back in the next.
- `_run_extract_inner` and `_run_search_inner` in forage's `app/main.py`: the master switch stops both reading and filling each cache, and the header then says `disabled`. That part comes from the code. The spike did not send a request with the cache off.
- The highest decision record on this branch is 0093. I took from the coordinator that pull request 301 has 0094.
- I ran nothing against the Mac or any live service.

## Findings

- **p1, resolved.** The list and the cache both go off in O2, and O1 needs O2. G1 now excepts the cookies. Spike 3 answers the question I asked about them.
- **p2, resolved.** The plan names a new draft record that replaces the one rule of ADR 0091, and the operator accepts it on the pull request. The three older records get a dated line.

## Notes

These do not block.

- The cookies work in both directions. Code in the sandbox can also set cookies that change what a site shows Hermes, for example by opening a link that signs the browser in to an account. Record 0095 should name that beside the traces, so the operator accepts the whole risk.
- Forage's `/metrics` still shows how many pages were read and when, without addresses. One sentence in the record covers it.
- Give the new `sed` line a `grep` that stops the start when it changed nothing, as the line for `workers` has. Without it, a new image could turn the cache on again unnoticed.
