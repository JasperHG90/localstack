---
type: spike
title: Spike openobserve-logs/4
description: does Alloy v1.19.2 accept loki.source.journal max_age and loki.source.file tail_from_end, skip old lines on a fresh start, and still send the first lines of a file discovered after start (new allocation, new .stdout.1, renamed .0)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:18:56+00:00'
slug: openobserve-logs
n: 4
outcome_written: true
---

# Spike openobserve-logs/4

does Alloy v1.19.2 accept loki.source.journal max_age and loki.source.file tail_from_end, skip old lines on a fresh start, and still send the first lines of a file discovered after start (new allocation, new .stdout.1, renamed .0)?

The command exited 1:

```
uv run --no-project python -u /tmp/claude-1000/spike-logs-r3/spike.py
```

## Outcome

**R3 is real: `tail_from_end = true` drops the first lines of every file Alloy finds after it starts (exit 1).** Local docker, Alloy v1.19.2, tmpfs storage (no stored positions), `local.file_match` with `sync_period = "5s"`, `loki.echo` as the sink, invented lines, 5 lines per case.
- (1) Holds. `alloy validate` accepts `loki.source.journal { max_age = "1h" }` and `loki.source.file { tail_from_end = true }`. A misspelled `max_agee` is refused, so the check is real.
- (2) Holds. A file that existed at start sent 0 of its 5 old lines. Lines appended after start: 5 of 5.
- (3) Fails. A new allocation's `api.stdout.0` written before the next sync: **0 of 5**. A new Nomad-style `web.stdout.1`: **0 of 5**. Lines written to that file after discovery: 5 of 5. Renaming `.0` away and writing a new `.0` kept 5 of 5, because the path already had a stored position and the open tailer saw the rotation. Nomad rotates by opening a new index file, so every allocation start and every rotation would lose the lines written before the next sync (up to `sync_period`). The source shows why: `tailer.go` sets `StartFromEnd` for any file with no stored position, with no "only at first start" check.
- Journal, untested (no journald in docker): from the v1.19.2 source, `sdjournal.seekToStart` seeks to `now - max_age` when there is no cursor, and also when the stored cursor is older than `max_age`. Default `max_age` is 7h, so a fresh start reads back at most `max_age`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-logs-r3/spike.py`, which the command used
