---
type: verdict
title: 'Verdict: hermes-reads-signal-and-telegram plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-reads-signal-and-telegram: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T19:20:18+00:00'
slug: hermes-reads-signal-and-telegram
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds: a Keychain key and SQLCipher for Signal, Telethon for Telegram, both behind the existing `mac` server and its guard. Three risks the plan does not list could break what it promises. Each can be fixed by a revision. p1 needs a spike, which needs no person at the Mac.

## Checked

- R1: settled by the spike. Both libraries load on the Mac's Python 3.14, and a read-only open works beside a writer.
- R2: settled for a run over ssh. The question fails at once with -25293. Not run from Nomad's session, but the same call is used there.
- R3: settled. `stdout.txt` shows the encrypted database. The Keychain item is inferred from the status not being "missing".
- Read `main.swift`, `server.py`, `build.sh`, the guard and the how-to in the `hermes-apple-tools` draft. `serve` sets HOME back to the user's, so Nomad's `HOME=/opt/data` does not hide the login keychain. Nomad runs in the logged-in user's session.
- Read Signal v8.39.3's `getSQLKey`, `keyDatabase` and its login-item code. The key's route is as the plan says.
- Read the facts against the prose. They agree.
- Nothing was run on the MacBook.

## Findings

**p1: the Keychain answer may not outlive an update.** `hermes-apple-tools/1` compared the app's designated requirement, which is what privacy permissions use. Keychain items have a second check, the partition list. From my knowledge of Apple's securityd source, a program that is neither Apple's nor signed with a team id gets the partition `cdhash:<this build>`. I did not measure this. `server.py` is inside the signed bundle, so even a change to one tool makes a new hash. The how-to and ADR 0081 promise that an update keeps the permissions.

Question for the spike: in a temporary unlocked keychain, make an item with one program, let build 1 of a self-signed app into its access list and partition list, and check that build 1 reads it with interaction off. Does build 2, same certificate and different code, still read it? If not, choose a design that holds, for example a small key reader that is signed once and not rebuilt with the server, or say in the plan and how-to that each update needs the click and the Mac's password again.

**p2: Signal Desktop has to be running.** `main.main.ts` around line 2321 sets `openAtLogin` only under `OS.isWindows()`. The Mac restarts by itself with automatic login, and only Nomad and the sandbox come back. Add a way to start Signal at login (its own setting in the how-to, or the role), and let the tool say when Signal is not running so old messages are not taken for new ones.

**p3: Telegram's sign-in codes are readable.** Leave the service chat 777000 out of the list, the read and any search, in code and with a test. A two-step password on the account helps, but the plan does not require one.

## Notes

Not findings:

- The spike says Signal's real database was never opened, because that needs the Keychain click. The plan should say so too. The prefix of `encryptedKey` in `config.json` can be checked over ssh now, to confirm it is the format the decoder expects.
- Both the gateway and the dashboard may start the `mac` server. Open the Telethon session per call, not at start, since its SQLite file locks.
- WhatsApp in `hermes-apple-tools` has the same gap as p2.
- Signal and Telegram share no mechanism and could ship apart. One ticket is still small enough, and the operator asked for both.
