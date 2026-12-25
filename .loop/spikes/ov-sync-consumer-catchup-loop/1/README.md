---
type: spike
title: Spike ov-sync-consumer-catchup-loop/1
description: 'on OpenViking v0.5.6-2, does temp_upload plus POST /api/v1/resources {to: D/name, source_name: name, wait: true} store a PDF, .html, .csv, .drawio and a large (tiled) PNG byte for byte at D/name/name like a small PNG, and which children does OpenViking generate beside it?'
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T20:37:47+00:00'
slug: ov-sync-consumer-catchup-loop
n: 1
outcome_written: true
---

# Spike ov-sync-consumer-catchup-loop/1

on OpenViking v0.5.6-2, does temp_upload plus POST /api/v1/resources {to: D/name, source_name: name, wait: true} store a PDF, .html, .csv, .drawio and a large (tiled) PNG byte for byte at D/name/name like a small PNG, and which children does OpenViking generate beside it?

The command exited 1:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl1/spike.sh
```

## Outcome

Exit 1: the risk is real for the resources route. On local v0.5.6-2 (oidc, SeaweedFS, pgvector, stub models), temp_upload plus add `{to: D/name, source_name: name, wait: true}` returned 200 in 0.8 to 1.7 s for every non-empty file, but only small.png (400x300) landed byte for byte at D/name/name. doc.pdf, page.html and data.csv became D/name/<stem>.md (markdown conversion: pdfplumber, html, firecrawl-anydoc), and flow.drawio became D/name/flow.drawio.md. big.png (5000x600, over the 4096 px limit in `utils/media_limits.py:12`) has no original at all (`parse/parsers/media/image.py:189-194`). It holds big_preview.jpg, big_grid.jpg and tiles/big_1_3_1_{1,2,3}.png. Empty .png and .csv got 400 "is empty or contains only whitespace" with no model calls.
Model calls per add (embeddings/chat/chat-with-image): pdf 11/6/0, html, csv and drawio 5/3/0 each, big.png 11/8/5, small.png 5/3/1.
content/write refuses to create any file whose extension is outside `.md .txt .json .yaml .yml .toml .py .js .ts` (`storage/content_write.py:126-138`, check at `:2561-2566`). It accepts an existing .html, .csv or .drawio (200, replaced), because an existing target skips the check (`:2549-2554`). Shown on a file made by fs/mv and on files made by batch-write.
Way out (fact, not the exit): POST /api/v1/content/batch-write `{root_uri: D, operations: [{uri: D/x, content | content_base64, mode: upsert}], wait: true}` stored pdf, html, csv, drawio, big.png and small.png byte for byte at the exact URI. It made no wrapper folder and no tiles, and the extension check runs only for memories (`:1244-1245`). Each write cost 3 to 5 embeddings and 2 or 3 chats, with one image chat for a PNG. root_uri must already exist (404 otherwise), and empty content was not tried.
Limits: one run, one sample per type, stub models. The parser registry is in `parse/registry.py:51-69`. The image extensions are in `parse/parsers/media/constants.py:6`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl1/spike.sh`, which the command used
- `files/drive.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl1/drive.py`, which the command used
- `files/fake.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl1/fake.py`, which the command used
- `files/mkconf.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl1/mkconf.py`, which the command used
