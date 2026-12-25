---
type: verdict
title: 'Verdict: openobserve-tool-calls-sql reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-tool-calls-sql: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T21:23:24+00:00'
slug: openobserve-tool-calls-sql
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. One scheduled `tool_calls` pipeline runs `tool_calls.sql`, and the push merges the SQL in with `jq --rawfile`. The push deletes the realtime pipeline and then the `tool_call_<i>` functions, POSTs with `start_at`, PUTs only on a difference, and refuses duplicate names. The VRL file is gone. My own gate stamp is green, and my own live recheck matches the author's numbers. No findings.

## Checked

- Gates: `gate_stamp openobserve-tool-calls-sql` was green (fingerprint ffe0c847...). pre_commit and cli_tests passed. r1 passed 3 tests, r2 3, r3 1, r4 7, r5 18, r6 (docker, local OpenObserve at the prod digest) 1, and r7 `kmctl check` exited 0.
- Script (`scripts/openobserve_push_genai_settings.sh`): read in full. The password reaches curl only through `-K -` on stdin. The realtime delete is limited to `source_type == "realtime"` and the name. The functions are deleted after it, which matches spike 3's 409. The script reads the pipelines again after the deletes, then picks a case: 0 means POST with `start_at` in microseconds, 1 means a subset check and then a PUT with id and version, and more than one means exit 1. A PUT drops `start_at`, which spike 3 shows does no harm once a cursor exists. Every curl runs with `-f`, so a failed delete stops the run.
- SQL: the WHERE clause reads only chat spans and `gen_ai_output_messages`. The rows it writes have operation `execute_tool`, so it never reads them back. `row_number` gives each call with no id its own span id. The final SELECT carries no usage, model or message columns.
- Eval rows: each test asserts its row's fails_when.
  - r1 pins the source type, the 2 nodes and 1 edge, the trigger, delay 10, and that the file holds no SQL.
  - r2 parses the final SELECT's aliases.
  - r3 checks argument order, that the VRL file is gone, `timestamp()` and depends_on.
  - r4 checks the exact write order, that `start_at` falls between the run's start and end, that the posted body equals the file plus the SQL, the PUT body, no writes on a second run, the duplicate refusal with no writes, and that the password is absent from argv, stdout and stderr.
  - r5: the shared fake now answers DELETE, refuses with 409 to delete a function a pipeline uses, and allows two scheduled pipelines with one name, which matches spike 3.
  - r6 checks the counts 2/0/10/3, the `tool` fallback, distinct span ids, the parent, session and agent, that the server accepts the POST, and the subset check against the stored pipeline.
- r8 (judgment): I reran the author's read-only scripts (counts only). The server holds one `tool_calls` pipeline: scheduled, enabled, delay 10, start_at 1797107429000000. It has no `tool_call_*` function. From start_at to now-11min: the SQL finds 19 calls in 12 chat spans, and 19 rows are stored, with 19 distinct span ids and 19 distinct call ids. 0 missing, 0 extra, and the multisets are equal. I judge r8 met.
- Consistency:
  - `.okf/components/openobserve.md` and `docs/reference/monitoring.md` no longer mention 8 functions or a cap. They describe the 10 minute delay, and the component page describes the cutover gap.
  - ADR 0059 only gains a dated `## Corrections` line. Its body is unchanged.
  - ADR 0061 is a draft with the required sections.
  - The 5 hour ingest limit claim matches spike:openobserve-logs/3.
  - No stale `tool_call.vrl` references remain outside `.loop/`.
  - services.tf edits only its `###` comment and one path, in the existing file.
- Client data: the tests and docs use invented names only.

## Findings

None.

## Notes

- A few prose semicolons and comma splices could be split: "On prod the worst lag was 81 s; Bifrost's..." in the component page, and "a PUT keeps the run cursor, a delete and POST would reset it" in the script header and the component page. This is style only, so it is not a finding.
- `row_number() OVER (PARTITION BY span_id)` has no ORDER BY, so which call gets which number is not fixed. That is harmless here because each window is read once.
