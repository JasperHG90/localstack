---
type: verdict
title: 'Verdict: hermes-triages-github-issues reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-triages-github-issues: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T12:05:22+00:00'
slug: hermes-triages-github-issues
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 to f5 are fixed. The new profile does what it was added for: the triage run sees nothing about the operator, and a missing profile makes Hermes refuse the run. But the profile also opens a way out of the sandbox for the rest of Hermes (f6). Its shell runs on the Mac, beside the tokens, and a turn can start in it by another door than the webhook.

`gate_stamp` is green, fingerprint f130e2771fa1: both gates and all 20 rows.

## Checked

- **f1 to f4.** Read the new `clean`, `problem`, `is_posted`, `post` and opener, and their tests. The tests cover a 502 after GitHub took the comment, a missing token file and a 301.
- **The rendered files.** Rendered the job's config step again from the staged tree. The plugin files, the routing and the profile's plugin list match the folder that the offline drivers use.
- **live/real.py.** Ran it myself. Every check passed: no canary text from memory, profile or persona in the run, and the operator's own chat still has all three.
- **A missing profile.** Ran the same driver with the `profiles` folder removed and the route kept. The signed event got 503 and no model call was made. So the claim from reading the source holds in a test.
- **The main profile next to a second one.** Ran the gateway with a `.env` without `NOMAD_ALLOC_DIR`, as the job writes it, because the drivers add that line. The GitHub server of the main profile still got its token. A cron job ran and delivered to Telegram. The email adapter started and dialed its IMAP server; I did not test a login or a message. The API server answered, and its shell still went to the ssh sandbox.
- **Doors into the triage profile.** `/p/triage/` on the API server gives 401, because the profile has no key of its own. The cron delivery `bot-chat:triage` works (f6).

## Findings

- **f1** (resolved). `BLANK` holds the characters I named and the other blank ones, and U+FE0F is stripped before the operator sees the draft.
- **f2** (resolved). The second approval finds the comment and does not post it again.
- **f3** (resolved). The draft stays waiting, and the reply says how to send it again.
- **f4** (resolved). `NoRedirect` turns the 301 into an error.
- **f5** (resolved). By the profile, and by the text in ADR 0083 and the component page.
- **f6** (blocking). What I ran: the job's own files in the real Hermes 1.1.2, with a cron job in the main profile that has `deliver: bot-chat:triage`. Its output became a turn in the triage profile. The model was offered `terminal`, `execute_code`, `write_file`, `read_file`, `delegate_task` and more. The made-up model called `terminal`, which ran on the host as the gateway's own user and read the main profile's `.env`. In production that file holds the Telegram, email and Nomad secrets, and the same user can read the GitHub token file. The main profile's shell is in the `hermes-runtime` job so that no agent can do this, and `platform_toolsets` gives `cronjob` to `telegram`, `email` and `a2a`. Two limits: I made the cron job with the `hermes cron` command. When an A2A turn tried to create one, Hermes asked that caller for approval first, and I did not test whether the caller can give it. The turn also needs the profile's folder to be not writable by others, which is the case with the usual umask. Before this change there was no second profile to deliver to. A fix in two parts: let the guard in the triage profile refuse everything that is not a triage run, whatever the platform is, and take `terminal`, `file`, `code_execution`, `web`, `skills`, `delegation` and `cronjob` away in the profile's `disabled_toolsets`, or give it the ssh backend. Add a test that a turn in this profile outside a webhook gets no tool.
- **f7** (not blocking). For the main profile the script runs `rm -rf` on each plugin and on `model-providers` before the copy. Do the same under `profiles/triage/plugins`.

## Notes

- `is_posted` reads the first 100 comments since an hour before the draft. On an issue with more new comments than that, a second approval could miss the earlier one. That is too rare to act on.
- `live/doors.py` and `live/real.py` write `NOMAD_ALLOC_DIR` into the main `.env`, which the job does not. It made no difference, as said above.
