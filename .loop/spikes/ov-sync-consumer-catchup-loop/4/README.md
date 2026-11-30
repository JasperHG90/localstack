---
type: spike
title: Spike ov-sync-consumer-catchup-loop/4
description: 'on OpenViking v0.5.6-2, which file types outside content/write''s allow-list (pdf, html, csv, drawio, images, svg, sh, .gitignore, LICENSE, Makefile, .DS_Store, docx, xlsx, pptx, zip, whitespace-only csv, raw binary) does temp_upload plus add {to: D/name, wait: true} accept with files left under D/name, is a refusal the same on retry, and what does add return when it outlasts its own timeout?'
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T21:18:49+00:00'
slug: ov-sync-consumer-catchup-loop
n: 4
outcome_written: true
---

# Spike ov-sync-consumer-catchup-loop/4

on OpenViking v0.5.6-2, which file types outside content/write's allow-list (pdf, html, csv, drawio, images, svg, sh, .gitignore, LICENSE, Makefile, .DS_Store, docx, xlsx, pptx, zip, whitespace-only csv, raw binary) does temp_upload plus add {to: D/name, wait: true} accept with files left under D/name, is a refusal the same on retry, and what does add return when it outlasts its own timeout?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl4/spike.sh
```

## Outcome

Exit 0 on local v0.5.6-2 (oidc, SeaweedFS, pgvector, stub models). Each type was added twice to a fresh D/name, using one small synthetic sample per type.
p1: 20 of 22 types returned 200 and left files under D/name, with the same tree on retry. pdf, html, csv, sh, .gitignore, LICENSE, Makefile, docx, xlsx and pptx become one STEM.md (`.gitignore` becomes gitignore.md). drawio becomes NAME.md. png, jpg, jpeg, gif, webp and excalidraw.png keep D/name/name. svg becomes icon.png. zip unpacks into a nested tree (notes/data/data.md...). A 4 KB random .bin became blob_1..3.md.
Refusals, the same on both tries: a whitespace-only .csv gets 400 INVALID_ARGUMENT ("is empty or contains only whitespace") and leaves nothing. A synthetic .DS_Store (Bud1 header plus random bytes) gets 500 PROCESSING_ERROR ("PostgreSQL text fields cannot contain NUL (0x00) bytes") but still leaves 6 files (DS_Store_1..4.md plus summaries). So a 500 does not mean "nothing stored". The "a file at any depth" rule counts that key as accepted, while the event path sees an error every time.
p4: OpenViking ignores the add's `timeout` (its source marks the field "Deprecated compatibility parameter; accepted and ignored"). With timeout 5, a 21.7 s add returned 200 "success" after 21.7 s. With timeout 120, a 151 s add returned 200 after 151 s. Both trees were complete when the response came. Only the client's timeout limits how long the consumer waits.
This settles p1 and p4. Limits: one sample per type, and the samples were made up, not taken from the live bucket. Whether a binary hits the NUL error depends on its bytes: the random .bin passed and the .DS_Store did not.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl4/spike.sh`, which the command used
- `files/drive.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl4/drive.py`, which the command used
- `files/fake.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl4/fake.py`, which the command used
- `files/mkconf.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl4/mkconf.py`, which the command used
