---
type: spike
title: Spike ov-sync-consumer-real-names/1
description: 'on OpenViking v0.5.6-2, where do add resource {to: D/name} and content/write put real bucket names holding spaces or other characters (sanitizing, truncation at 50, collisions), does the response say where, and does a recursively deleted text folder stay listed?'
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-01T21:32:26+00:00'
slug: ov-sync-consumer-real-names
n: 1
outcome_written: true
---

# Spike ov-sync-consumer-real-names/1

on OpenViking v0.5.6-2, where do add resource {to: D/name} and content/write put real bucket names holding spaces or other characters (sanitizing, truncation at 50, collisions), does the response say where, and does a recursively deleted text folder stay listed?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-rn1/spike.sh
```

## Outcome

Exit 0 on local v0.5.6-2 (oidc, SeaweedFS, pgvector, stub models): 52 names, 52 landed where the rule below predicts, 0 mismatches. Rule, from the source: add's `to` and content/write's `uri` both pass `normalize_storage_target_uri` (`openviking/utils/path_safety.py:45-73`), which rewrites only path segments that hold whitespace, with `VikingURI.sanitize_segment` (`openviking_cli/utils/uri.py:254-290`): each char outside `[\w . -]` (plus Latin-1/ext, Cyrillic, Arabic, CJK) becomes `_`, runs of `_` merge, `_` and `.` are stripped from both ends, the result is cut to 50 chars with no hash (so `.pdf` can be cut), Win32 device stems get a `_` prefix. Segments with no whitespace stay byte for byte (`odd+[x]&y:z#1,2.png`, `con.pdf`, 150-char `+` jsonl names). Called from `parse/tree_builder.py:98-113` (add) and `storage/content_write.py:561` (write).
Real keys: 23 of 1361 change (16 pdf, 1 jpg, 4 txt, 2 md). `[TKT-1946] Implementing the production gate - ACME JIRA.pdf` lands at `TKT-1946_Implementing_the_production_gate_-_RITUA`, as production showed; `Week 1- Intake.md` at `Week_1-_Intake.md`. The raw URI then stats 404. A folder segment with a space is rewritten too (`sub dir/` to `sub_dir/`). The file inside an add folder uses another sanitizer (`parse/parsers/markdown.py:1083`, drops chars, hash-cuts at 50), but the consumer only needs the folder.
Collisions are not handled: keys sharing the first 50 sanitized chars, or differing only in spaces/punctuation (`Teams _ Datadog.pdf` and `Teams Datadog.pdf`), map to one folder and the later add replaces the earlier. No real-key collisions exist today (checked over all 1361).
The response says where: add returns `result.root_uri` = the stored folder, content/write returns `result.uri` = the stored file, both matched the prediction in 52/52. fs/ls, stat and DELETE do NOT normalize: DELETE of the raw spaced URI returns 200 with `estimated_deleted_count: 0` and the sanitized file stays.
Text-folder ghost reproduced 4/4: after deleting a folder's last text file (only `.abstract.md`/`.overview.md` left) and a recursive DELETE (200, count 2), the folder is still listed in its parent, stat 200, `ls` `[]`, at 0, 5 and 30 s. Same for plain names, two files, and the production folder; v0.5.6 leaves every recursively deleted folder as an empty ghost, text folders included.
Settles risk 1. Limits: one run, synthetic 1-page bodies with the real names, local stub models; stdout.txt kept only its last 20 KB (the result table, collisions and ghost sections; per-key detail was cut).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-rn1/spike.sh`, which the command used
- `files/drive.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-rn1/drive.py`, which the command used
- `files/fake.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-rn1/fake.py`, which the command used
- `files/mkconf.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-rn1/mkconf.py`, which the command used
