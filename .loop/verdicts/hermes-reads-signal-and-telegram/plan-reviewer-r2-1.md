---
type: verdict
title: 'Verdict: hermes-reads-signal-and-telegram plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-reads-signal-and-telegram: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T19:25:29+00:00'
slug: hermes-reads-signal-and-telegram
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

p2 and p3 are fixed. p1 stays open: the plan moved to an item of the app's own, but the spike behind that ran where the check in question was switched off. Storing the copy in a file closes it without another spike.

## Checked

- Read the revised plan and its facts. They agree.
- Read spike 2's script and output line by line against R4.
- R1 to R3 stand as in round 1.
- Nothing was run on the MacBook.

## Findings

**p1: spike 2 does not show what R4 says.** Its own output shows the gap. After `== partition list teamid:U68MSDN6DR`, both builds still read the item, though neither has that team id. After the list named only build 1's hash, build 2 still read it. With the check in force, both reads by build 2 should have failed. The spike's README says these lists "prove nothing", but they do show that the check was not active for that item, so the first result, build 2 reading it, says nothing about a keychain where it is active.

The likely cause, from my knowledge of Apple's securityd source and not measured: macOS gives the partition check only to keychains in `~/Library/Keychains`. The spike's keychain was in `/tmp/partition.*`. The login keychain is in that folder. There, an item made by build 1 would get the partition `cdhash:<build 1>`, and build 2 would be refused with interaction off.

Either of these closes it:

1. Keep the copy in a file that only the Mac's user can read, next to the Telegram session. The plan already accepts that protection for a file that opens the whole Telegram account. Nothing then depends on the Keychain after the first click, and no spike is needed. I recommend this one.
2. Repeat the spike with the temporary keychain in `~/Library/Keychains/`. It needs a control: after setting a partition list that excludes both builds, both reads must fail. Only then does a successful read by build 2 count.

**p2: resolved.** The tools start the app and say to ask again.

**p3: resolved.** The service chat is out of the lists and refused by id.

## Notes

Not findings:

- Telegram can also send a sign-in code by SMS or mail, which the tools of `hermes-apple-tools` can read. A line in the how-to telling the operator to turn on Telegram's two-step password covers every route.
- Start Signal and WhatsApp in the background, so that no chat comes to the front and gets marked as read.
