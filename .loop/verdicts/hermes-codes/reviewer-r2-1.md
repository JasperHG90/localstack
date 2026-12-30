---
type: verdict
title: 'Verdict: hermes-codes reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-codes: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T19:20:44+00:00'
slug: hermes-codes
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All four findings of round 1 are fixed, and the new ssh wrapper does what it says. I found nothing new to fix.

## Checked

- **Gates.** I ran `gate_stamp hermes-codes`: green, fingerprint `d0871ce3415a`, both gates and r1 to r13. `kmctl check` passed.
- **The proxy.** I read the new code and ran my round 1 attacks again on this tree. Nothing outside the allowed refs, owner or public repositories went upstream. A Content-Length of -1, a negative chunk size and a body shorter than its length are now refused before anything is sent to GitHub.
- **Memory.** Twelve connections each announced a chunk of 400 MiB and sent 60 MiB. Four were turned away, eight were held, and the proxy used 39 MB.
- **New proxy tests.** They cover bad lengths in both forms, the connection limit, and a push that works after the slots are free again. The 60 seconds have no test. I checked that by reading.
- **The ssh wrapper.** It changes only the call `-O exit` in the place Hermes 0.23.4 is said to use, and hands every other call on unchanged. The test runs the script with a stand-in for ssh, a path with a space in it, and a command that contains the text `-O exit`. The folder is the first in `PATH` for both `hermes` and `dashboard`. I did not have Hermes's source here, so the form of its call rests on the comment and on spike 3.
- **r14, by judgment: met.** Spike 2 shows Go, Rust, the allowed push and the refused `main`. Spike 3 shows session_search, delegation, todo and vision through the API of the running gateway, and tts in a cron job of the same gateway. The row asks for the live gateway and does not name Telegram. That Telegram gets all five comes from Hermes's own function on the live config.
- **Eleven minutes.** The two times in spike 3 are 660 seconds apart, and three idle chats were closed meanwhile.

## Findings

- **f1**: resolved, in `_body` and `_copy`, with tests.
- **f2**: resolved by spike 3.
- **f3**: resolved.
- **f4**: resolved by the 1 MiB copies, `timeout = 60` and the eight slots.

## Notes

- Nobody has yet sent a photo or received a voice reply on Telegram itself. The operator should try both once.
- The live 3 MB push through the changed proxy is the builder's report. I saw no record of it. r4 covers the same push offline.
- Code in the sandbox can hold all eight connections and so block its own pushes. That harms nothing else.
- A caller that goes silent gets "GitHub could not be reached: TimeoutError", which names the wrong cause.
