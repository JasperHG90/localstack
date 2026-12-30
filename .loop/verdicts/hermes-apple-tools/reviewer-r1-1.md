---
type: verdict
title: 'Verdict: hermes-apple-tools reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-apple-tools: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T20:03:46+00:00'
slug: hermes-apple-tools
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The limits hold: I found no way to send or delete, no way past the guard inside Hermes 0.23.4, and no way to read files outside the three folders. Three defects block. Changing a repeating event edits the wrong occurrence, dates come out a day early for all-day events, and one crafted mail can freeze the server. Four smaller findings do not need my second look.

## Checked

- **Gates.** `gate_stamp hermes-apple-tools` is green: pre_commit, cli_tests and r1 to r15, fingerprint 6db265cc.
- **Rows r1 to r15.** I read each test against its `fails_when`. They assert it, except the gap in r2 (f5). r6 and parts of r12 read Swift as text, as the rows say.
- **r16, judged from spike 3.** The record has three builds that meet the first requirement, a run with no change, 23 tools over MCP, the gateway connected and the guard's refusal. One answer in it, from mail_read, does not name what is missing (f4). The rest meets the row.
- **Guard.** I read Hermes 0.23.4 on the Mac. `tool_call` is unwrapped before the hook in the agent loop, and `handle_function_call` fires the hook again with the real tool name, so odd spellings inside the wrapper do not get past it. A hook that raises or times out blocks the call. Cron sets the platform to empty and the cron flag to 1.
- **Drafts.** The AppleScript compiles on the Mac. I renamed the handler so that nothing ran. Values go in as arguments.
- **Stopping.** I started `MacTools serve` over ssh and sent it SIGTERM: the app and its Python both ended.
- **textutil.** Converting HTML with a remote image to text made no request to a local listener.
- **Dates and regex.** Measured, see f2 and f3.
- **Private data.** I saw nothing in the diff or the three spike records that identifies a client, employer or person beyond the operator's handle.

## Findings

- **f1 (blocking).** All occurrences of a repeating event share one `eventIdentifier`, and Apple documents that `event(withIdentifier:)` returns the first occurrence. "Move tomorrow's standup to 10" therefore detaches and moves the first standup ever, leaves tomorrow's alone, and reports success. Let the caller say which occurrence (for example its start), find it with a predicate, and run the guest check on that occurrence. Or refuse repeating events. This comes from Apple's documented behaviour and the code; I did not run it on a real calendar.
- **f2 (blocking).** `ISO8601DateFormatter()` writes UTC by default. On the Mac, local midnight on 31 December 2026 came out as `2026-12-30T23:00:00Z`. All-day events, reminders due on a day and birthdays all start at local midnight, so the model reads the day before. Hermes itself runs in UTC and cannot correct it. A birthday without a year came out as `0001-05-03T23:42:30Z`. Set the formatter to the local time zone, and give all-day events and birthdays as plain dates.
- **f3 (blocking).** `plain()` on a body of repeated `<style>` took 1.5 s for 10,000, 6.1 s for 20,000 and 24 s for 40,000 tags (280 KB). A few megabytes would run for an hour or more. Python's `re` holds the global lock, so every other tool stops too and the server cannot exit when Hermes leaves. Anyone can send such a mail. Use a real HTML parser or a linear pattern, and add a test with a time limit.
- **f4.** `mail_read` does not check that the index can be opened, so spike 3 shows "Mail has no copy of this mail on the Mac, or no mail has this id" where Full Disk Access is missing. In `rows()`, "unable to open" also covers a file that does not exist, so with Full Disk Access on and Messages never signed in, a person is sent to a switch that is already on.
- **f5.** I closed a WAL database cleanly and read it through `rows()`: `-shm` and `-wal` files appeared and stayed. That is harmless and normal for SQLite, but the test should use WAL databases and say what is allowed.
- **f6.** I started `MacTools serve` from a plain ssh session with no change to anything. The operator accepted the wider risk, but the record should say how low the bar is: any native program on the Mac that runs as this user, including the npm server Hermes starts for GitHub.
- **f7.** Check the exit status of `textutil` and refuse with its message.

## Notes

The WhatsApp reader has not met a real database, as spike 2 says. Reading real calendars and leaving a real draft also wait for the operator's clicks.
